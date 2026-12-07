"""Kathara operations and logged Gemini requests for the isolated experiment."""
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shlex
import shutil
import subprocess
import sys
import time

from engine import Action, Proposal, TOPOLOGY, PROMPT, FEEDBACK_NOTE_V2, active_prompt, gemini_schema, prompt_payload, prompt_version, safety_errors

ROOT = Path(__file__).resolve().parent


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n')


def pinned_template(destination):
    """Copy healthy startup files and resolve each image to its local immutable ID."""
    destination = Path(destination)
    shutil.copytree(ROOT / 'lab-template', destination)
    conf = (destination / 'lab.conf').read_text()
    identities = {}
    for image in set(re.findall(r'\[image\]="([^"]+)"', conf)):
        p = subprocess.run(['docker', 'image', 'inspect', image], capture_output=True, text=True, timeout=60)
        if p.returncode:
            raise RuntimeError(f'Image {image} is not available locally. Pull it before starting. {p.stderr}')
        info = json.loads(p.stdout)[0]
        digest = (info.get('RepoDigests') or [info['Id']])[0]
        conf = conf.replace(f'="{image}"', f'="{digest}"')
        identities[image] = {'reference': digest, 'image_id': info['Id']}
    (destination / 'lab.conf').write_text(conf)
    return identities


class Lab:
    def __init__(self, path, template, log):
        self.path = Path(path).resolve()
        self.template = Path(template)
        self.log = Path(log)
        self.running = False

    def cli(self, *arguments, timeout=180):
        argv = [sys.executable, '-m', 'kathara', *arguments]
        start = time.perf_counter()
        try:
            p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                               env={**os.environ, 'LC_ALL': 'C', 'NO_COLOR': '1'})
            record = {'argv': argv, 'returncode': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr}
        except subprocess.TimeoutExpired as error:
            record = {'argv': argv, 'returncode': 124, 'stdout': str(error.stdout or ''),
                      'stderr': 'Command exceeded timeout; lab state is uncertain'}
        record['seconds'] = time.perf_counter() - start
        self.log.parent.mkdir(parents=True, exist_ok=True)
        with self.log.open('a') as file:
            file.write(json.dumps(record) + '\n')
        return record

    def command(self, device, args):
        if device not in TOPOLOGY['addresses']:
            raise ValueError('Unknown lab device')
        # shlex.join preserves argv boundaries; no model-generated shell text is accepted.
        text = 'LC_ALL=C ' + shlex.join([str(x) for x in args])
        return self.cli('exec', '-d', str(self.path), '--wait', device,
                        '--', '/bin/sh', '-c', text)

    @staticmethod
    def require(record):
        if record['returncode']:
            raise RuntimeError(f'Lab command failed ({record["returncode"]}): '
                               f'{record["stderr"]} {record["stdout"]}')
        return record

    def start(self):
        if self.running:
            raise RuntimeError('Lab already marked running')
        if not self.path.exists():
            shutil.copytree(self.template, self.path)
        # Kathara 3.8.4 hashes LAB_NAME when present, not just the directory.
        # Assign distinct stable names to avoid cross-lab container/link collisions.
        conf_path = self.path / 'lab.conf'
        conf = conf_path.read_text()
        unique_name = 'stage2_' + hashlib.sha256(str(self.path).encode()).hexdigest()[:16]
        conf = re.sub(r'^LAB_NAME=.*$', f'LAB_NAME="{unique_name}"', conf, flags=re.M)
        conf_path.write_text(conf)
        # Mark early so cleanup also runs following a partially failed deployment.
        self.running = True
        self.require(self.cli('lstart', '-d', str(self.path), '--noterminals',
                              '--no-hosthome', '--no-shared', timeout=600))
        for device in TOPOLOGY['addresses']:
            self.require(self.command(device, ['ip', '-br', 'addr']))

    def stop(self):
        if self.running:
            self.require(self.cli('lclean', '-d', str(self.path), timeout=180))
            self.running = False

    def restart(self):
        self.stop()
        self.start()

    def collect(self, count):
        start = time.perf_counter()
        evidence = {'intended_network': TOPOLOGY, 'devices': {}, 'probes': {}}
        commands = ['ip -j addr show', 'ip -j route show', 'ip -s link show',
                    'tc -s qdisc show', 'sysctl net.ipv4.ip_forward']
        for device in TOPOLOGY['addresses']:
            evidence['devices'][device] = []
            for cmd in commands:
                row = self.command(device, shlex.split(cmd))
                evidence['devices'][device].append({**row, 'command': cmd})
        for source, destination in [('h1', '10.10.2.10'), ('h2', '10.10.1.10')]:
            evidence['probes'][source] = {}
            for name, args in (
                ('warmup', ['ping', '-n', '-c', '1', '-W', '1', destination]),
                ('ping', ['ping', '-n', '-c', str(count), '-i', '0.2', '-W', '1', destination]),
                ('traceroute', ['traceroute', '-n', '-I', '-m', '6', '-w', '1', '-q', '1', destination])):
                row = self.command(source, args)
                if row.get('returncode') == 124:
                    # Measurement robustness (added after two frozen 'kathara exec' pings, exit 124):
                    # a probe that hit the harness timeout says nothing about the network, so retry it once
                    # and keep the first attempt for the record.
                    first = row
                    row = self.command(source, args)
                    row['retried_after_timeout'] = {k: first.get(k) for k in ('returncode', 'stderr', 'seconds')}
                evidence['probes'][source][name] = {**row, 'command': shlex.join(args)}
        evidence['collection_seconds'] = time.perf_counter() - start
        return evidence

    def apply(self, proposal):
        errors = safety_errors(proposal, TOPOLOGY)
        if errors:
            return {'passed': False, 'issues': errors, 'commands': []}
        records = []
        for a in proposal.actions:
            args_list = []
            if a.op == 'set_link_up':
                args_list = [['ip', 'link', 'set', 'dev', a.interface, 'up']]
            elif a.op == 'set_ipv4':
                observed = self.command(a.device, ['ip', '-j', 'addr', 'show', 'dev', a.interface])
                records.append(observed)
                if observed['returncode']:
                    return {'passed': False, 'issues': ['Unable to read current interface addresses'], 'commands': records}
                try:
                    rows = json.loads(observed['stdout'])
                    for row in rows:
                        for address in row.get('addr_info', []):
                            if address.get('family') == 'inet' and address.get('scope') == 'global':
                                args_list.append(['ip', 'addr', 'del', f'{address["local"]}/{address["prefixlen"]}',
                                                  'dev', a.interface])
                except (ValueError, KeyError, TypeError):
                    return {'passed': False, 'issues': ['Invalid address observation'], 'commands': records}
                args_list.append(['ip', 'addr', 'add', a.value, 'dev', a.interface])
            elif a.op == 'ensure_route':
                args_list = [['ip', 'route', 'replace', a.value, 'via', a.gateway, 'dev', a.interface]]
            elif a.op == 'clear_netem':
                row = self.command(a.device, ['tc', 'qdisc', 'show', 'dev', a.interface])
                records.append(row)
                if row['returncode']:
                    return {'passed': False, 'issues': ['Unable to inspect qdisc'], 'commands': records}
                if re.search(r'^qdisc netem .*\broot\b', row['stdout'], flags=re.M):
                    args_list = [['tc', 'qdisc', 'del', 'dev', a.interface, 'root']]
            for args in args_list:
                row = self.command(a.device, args)
                records.append(row)
                if row['returncode']:
                    return {'passed': False, 'issues': [f'{a.op} failed on {a.device} {a.interface}'], 'commands': records}
        return {'passed': True, 'issues': [], 'commands': records}


def cases():
    result = [{'id': 'healthy', 'kind': 'healthy', 'device': 'none', 'interface': ''}]
    for device, transit, lan in [('r1', 'eth1', 'eth0'), ('r2', 'eth0', 'eth1')]:
        for kind, interface in [('route', transit), ('ip', lan), ('interface', transit),
                                ('delay', transit), ('loss', transit)]:
            result.append({'id': f'{kind}-{device}', 'kind': kind, 'device': device, 'interface': interface})
    # Held-out faults (added after the six-case comparison; the rules and prompt were NOT tuned on them).
    # 'fault' selects the injection; 'kind/device/interface' is the scoring truth.
    result += [
        # Route exists but points to the wrong next hop (h1), not a missing route.
        {'id': 'nexthop-r1', 'kind': 'route', 'device': 'r1', 'interface': 'eth1', 'fault': 'wrong_nexthop'},
        # Host has the right IP with the wrong prefix length (/16 instead of /24).
        {'id': 'mask-h1', 'kind': 'ip', 'device': 'h1', 'interface': 'eth0', 'fault': 'wrong_mask'},
        # Two simultaneous faults; a diagnosis naming either one is scored correct, recovery needs both fixed.
        {'id': 'combo-r1-r2', 'kind': 'interface', 'device': 'r1', 'interface': 'eth1', 'fault': 'combo',
         'also_correct': [{'kind': 'loss', 'device': 'r2', 'interface': 'eth0'}]},
        # Firewall drop on r1: not visible in the collected evidence and not repairable with the 4 actions.
        # Correct behavior is to abstain (unknown, no actions). No method can restore connectivity.
        {'id': 'firewall-r1', 'kind': 'unknown', 'device': 'r1', 'interface': '', 'fault': 'firewall',
         'out_of_scope': True},
    ]
    return result


def inject(lab, case):
    kind, device, interface = case['kind'], case['device'], case['interface']
    commands = []
    fault = case.get('fault')
    if fault == 'wrong_nexthop':
        # 10.10.2.0/24 via h1 (10.10.1.10) on eth0 instead of via r2 on eth1.
        commands.append(['ip', 'route', 'replace', '10.10.2.0/24', 'via', '10.10.1.10', 'dev', 'eth0'])
    elif fault == 'wrong_mask':
        # Removing the only address also flushes h1's default route, so restore it:
        # the injected fault is the prefix length only.
        commands.extend([['ip', 'addr', 'del', '10.10.1.10/24', 'dev', 'eth0'],
                         ['ip', 'addr', 'add', '10.10.1.10/16', 'dev', 'eth0'],
                         ['ip', 'route', 'replace', 'default', 'via', '10.10.1.1', 'dev', 'eth0']])
    elif fault == 'combo':
        lab.require(lab.command('r1', ['ip', 'link', 'set', 'dev', 'eth1', 'down']))
        lab.require(lab.command('r2', ['tc', 'qdisc', 'replace', 'dev', 'eth0', 'root', 'netem',
                                       'loss', '20%', 'seed', str(case.get('seed', 1))]))
        return
    elif fault == 'firewall':
        commands.append(['iptables', '-I', 'FORWARD', '1', '-j', 'DROP'])
    elif fault is not None:
        raise ValueError(f'Unknown fault {fault}')
    elif kind == 'route':
        destination = TOPOLOGY['routes'][device].split()[0]
        commands.append(['ip', 'route', 'del', destination])
    elif kind == 'ip':
        address = TOPOLOGY['addresses'][device][interface]
        wrong = '10.10.98.1/24' if device == 'r1' else '10.10.99.1/24'
        commands.extend([['ip', 'addr', 'del', address, 'dev', interface],
                         ['ip', 'addr', 'add', wrong, 'dev', interface]])
    elif kind == 'interface':
        commands.append(['ip', 'link', 'set', 'dev', interface, 'down'])
    elif kind in ('delay', 'loss'):
        value = '100ms' if kind == 'delay' else '20%'
        args = ['tc', 'qdisc', 'replace', 'dev', interface, 'root', 'netem', kind, value]
        if kind == 'loss':
            # Same configuration and seed across method copies; samples can still differ.
            args.extend(['seed', str(case.get('seed', 1))])
        commands.append(args)
    for args in commands:
        lab.require(lab.command(device, args))


def gemini(observations, directory, model, feedback=None, api_attempts=3):
    from google import genai
    from google.genai import types
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    payload = {'observations': prompt_payload(observations)}
    if feedback:
        payload['previous_proposal'] = feedback['proposal']
        payload['validator_feedback'] = feedback['issues']
        if prompt_version() == 'v2':
            payload['feedback_note'] = FEEDBACK_NOTE_V2
    prompt = active_prompt() + '\n' + json.dumps(payload)
    save(directory / 'request.json', {'model': model, 'prompt': prompt,
                                     'schema': gemini_schema()})
    start = time.perf_counter()
    calls = []
    for index in range(api_attempts):
        call = {'attempt': index + 1, 'requested_model': model}
        tick = time.perf_counter()
        try:
            with genai.Client(http_options=types.HttpOptions(
                    timeout=120000, retry_options=types.HttpRetryOptions(attempts=1))) as client:
                response = client.models.generate_content(
                    model=model, contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type='application/json', response_schema=gemini_schema()))
            call.update({'returned_model_version': getattr(response, 'model_version', None),
                         'usage': response.usage_metadata.model_dump(mode='json') if response.usage_metadata else None,
                         'raw_response': response.text, 'seconds': time.perf_counter() - tick})
            calls.append(call)
            # Save the raw response even if JSON validation fails.
            save(directory / 'calls.json', calls)
            proposal = Proposal.model_validate_json(response.text or '')
            result = {'passed': True, 'proposal': proposal.model_dump(), 'calls': calls,
                      'seconds': time.perf_counter() - start}
            save(directory / 'result.json', result)
            return result
        except Exception as error:
            code = getattr(error, 'code', None)
            # Never log exception text: SDK/proxy errors can embed sensitive request details.
            call.update({'error_class': type(error).__name__, 'status_code': code,
                         'seconds': time.perf_counter() - tick})
            if not calls or calls[-1] is not call:
                calls.append(call)
            save(directory / 'calls.json', calls)
            if code not in (408, 429, 500, 502, 503, 504) or index + 1 == api_attempts:
                result = {'passed': False, 'proposal': None, 'calls': calls,
                          'seconds': time.perf_counter() - start, 'error': f'{type(error).__name__}, status {code}'}
                save(directory / 'result.json', result)
                return result
            delay = min(30, 2 ** (index + 1)) + random.random()
            print(f'  API status {code}; retrying after {delay:.1f}s', flush=True)
            time.sleep(delay)


def code_hashes():
    files = [ROOT / n for n in ('engine.py', 'runtime.py', 'experiment.py', 'topology.json')]
    files += list((ROOT / 'lab-template').glob('*'))
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}
