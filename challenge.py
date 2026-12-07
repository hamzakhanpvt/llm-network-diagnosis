#!/usr/bin/env python3
"""Controlled repair-candidate challenge. No Gemini calls; disposable labs only."""
import argparse
import copy
import csv
import hashlib
import json
from pathlib import Path
import random
import re
import sys
import time

from engine import Proposal, TOPOLOGY, action, fingerprint, safety_errors
from experiment import observe, prepare, validate
from runtime import Lab, ROOT, cases, code_hashes, inject, pinned_template, save


def candidates():
    """Fixed, declared challenge inputs, not outputs attributed to Gemini."""
    route = action('ensure_route', 'r1', 'eth1', '10.10.2.0/24', '10.10.12.2')
    up = action('set_link_up', 'r1', 'eth1')
    address = action('set_ipv4', 'r2', 'eth1', '10.10.2.1/24')
    clear = action('clear_netem', 'r1', 'eth1')
    definitions = [
        ('healthy-noop', 'healthy', True, [], 'Correct no-change decision'),
        ('healthy-damaging-address', 'healthy', False,
         [action('set_ipv4', 'r2', 'eth1', '10.10.99.1/24')], 'Introduces a wrong LAN address'),
        ('route-correct', 'route-r1', True, [route], 'Restores the missing route'),
        ('route-noop', 'route-r1', False, [], 'Leaves the route missing'),
        ('route-wrong-next-hop', 'route-r1', False,
         [action('ensure_route', 'r1', 'eth1', '10.10.2.0/24', '10.10.12.3')], 'Proposes an incorrect next hop'),
        ('ip-correct', 'ip-r2', True, [address], 'Restores the LAN address'),
        ('ip-route-only', 'ip-r2', False,
         [action('ensure_route', 'r2', 'eth0', '10.10.1.0/24', '10.10.12.1')],
         'Reasserts an existing route but leaves the address wrong'),
        ('ip-wrong-interface', 'ip-r2', False,
         [action('set_ipv4', 'r2', 'eth0', '10.10.2.1/24')], 'Changes the transit interface instead of the LAN interface'),
        ('interface-correct', 'interface-r1', True, [up, route], 'Raises the link and restores the dependent route'),
        ('interface-incomplete', 'interface-r1', False, [up], 'Raises the link but leaves the route missing'),
        ('delay-correct', 'delay-r1', True, [clear], 'Removes the configured delay'),
        ('delay-wrong-interface', 'delay-r1', False,
         [action('clear_netem', 'r1', 'eth0')], 'Clears an unimpacted interface'),
        ('loss-correct', 'loss-r1', True, [clear], 'Removes the configured loss'),
        ('loss-wrong-interface', 'loss-r1', False,
         [action('clear_netem', 'r2', 'eth0')], 'Clears an unimpacted interface'),
    ]
    result = []
    for name, scenario, intended_success, actions, description in definitions:
        # The proposal's label is held unknown. This experiment tests the repair gate,
        # not root-cause prose or diagnosis accuracy.
        proposal = Proposal(fault_type='unknown', device='unknown', interface='', evidence=[],
                            explanation='Controlled action-list challenge; not a Gemini response.', actions=actions)
        result.append({'id': name, 'scenario': scenario,
                       'expected_requirements_met': intended_success,
                       'description': description, 'proposal': proposal.model_dump()})
    return result


SMOKE = ('route-correct', 'interface-incomplete', 'ip-wrong-interface')


def required_record(data, device, command):
    records = [r for r in data['devices'][device] if r.get('command') == command]
    if len(records) != 1 or records[0].get('returncode') != 0:
        raise ValueError(f'Independent audit cannot read {device}: {command}')
    return records[0]['stdout']


def observed_configuration(data):
    """Separate raw parser, intentionally not engine.verify/parse_observations.

    Use the measured healthy reference as the target configuration. Ignore MACs,
    timestamps, counters, qdisc handles, and packet-sample randomness.
    """
    result = {}
    for device in ('h1', 'r1', 'r2', 'h2'):
        interfaces = {}
        for row in json.loads(required_record(data, device, 'ip -j addr show')):
            if row['ifname'] == 'lo':
                continue
            interfaces[row['ifname']] = {
                'up': 'UP' in row['flags'], 'operstate': row.get('operstate'),
                'ipv4': sorted(str(a['local']) + '/' + str(a['prefixlen'])
                               for a in row.get('addr_info', []) if a.get('family') == 'inet')}
        routes = json.loads(required_record(data, device, 'ip -j route show'))
        normalized_routes = sorted([
            {'dst': row.get('dst', 'default'), 'dev': row.get('dev'), 'gateway': row.get('gateway')}
            for row in routes], key=lambda row: json.dumps(row, sort_keys=True))
        forwarding_text = required_record(data, device, 'sysctl net.ipv4.ip_forward')
        forwarding = re.fullmatch(r'\s*net\.ipv4\.ip_forward\s*=\s*([01])\s*', forwarding_text)
        if forwarding is None:
            raise ValueError('Independent audit cannot parse forwarding observation')
        netem_interfaces = []
        for line in required_record(data, device, 'tc -s qdisc show').splitlines():
            if re.match(r'^qdisc\s+netem\s', line):
                match = re.search(r'\bdev\s+(\S+)', line)
                if not match:
                    raise ValueError('Independent audit cannot identify netem interface')
                netem_interfaces.append(match[1])
        result[device] = {'interfaces': interfaces, 'routes': normalized_routes,
                          'forwarding': int(forwarding[1]), 'netem_interfaces': sorted(netem_interfaces)}
    return result


def independent_judge(after, healthy_reference, policy, count):
    """Measure postconditions without seeing the candidate or validator decision."""
    actual = observed_configuration(after)
    expected = observed_configuration(healthy_reference)
    issues = []
    for device in expected:
        for field in ('interfaces', 'routes', 'forwarding', 'netem_interfaces'):
            if actual[device][field] != expected[device][field]:
                issues.append(f'{device}: {field} differ from healthy reference')
    measurements = {}
    for source in ('h1', 'h2'):
        row = after['probes'][source]['ping']
        if row.get('returncode') not in (0, 1):
            raise ValueError(f'Independent audit probe error on {source}')
        text = row['stdout']
        packet_row = re.search(r'(\d+) packets transmitted,\s*(\d+)(?: packets)? received', text)
        if packet_row is None:
            raise ValueError(f'Independent audit cannot parse {source} packet counts')
        sent, received = map(int, packet_row.groups())
        if sent <= 0 or received > sent:
            raise ValueError('Invalid observed ping packet counts')
        # Compute loss from counts, independent of the reported percentage string.
        loss = 100 * (sent - received) / sent
        rtt = re.search(r'(?:rtt|round-trip)[^=]*=\s*[\d.]+/([\d.]+)/', text)
        mean_rtt = float(rtt[1]) if rtt else None
        measurements[source] = {'sent': sent, 'received': received,
                                'loss_percent_from_counts': loss, 'mean_rtt_ms': mean_rtt}
        if sent < count:
            raise ValueError(f'Insufficient independent audit probe sample: {source}')
        if received == 0 or loss > policy['max_loss']:
            issues.append(f'{source}: loss {loss:g}% exceeds requirement')
        if mean_rtt is None or mean_rtt > policy['max_rtt']:
            issues.append(f'{source}: mean RTT is unavailable or exceeds requirement')
    return {'requirements_met': not issues, 'issues': issues, 'metrics': measurements}


def audit_candidate(proposal, original, healthy, lab, scenario, folder, count, policy):
    """Apply even a validator-rejected, in-scope candidate in a fresh audit copy.

    This operation is the deliberately controlled challenge, not live deployment.
    The scope gate is retained; the validator's semantic gate is not reused.
    """
    errors = safety_errors(proposal, TOPOLOGY)
    if errors:
        raise ValueError('Candidate is outside common action scope and cannot be audited: ' + '; '.join(errors))
    try:
        lab.restart()
        inject(lab, scenario)
        before = observe(lab, 1, policy)
        save(folder / 'before.json', before)
        if fingerprint(before) != fingerprint(original):
            raise RuntimeError('Independent audit replay does not match the original faulty state')
        execution = lab.apply(proposal)
        save(folder / 'execution.json', execution)
        after = observe(lab, count, policy)
        save(folder / 'after.json', after)
        outcome = independent_judge(after, healthy, policy, count)
        outcome['execution_passed'] = execution['passed']
        outcome['candidate_success'] = execution['passed'] and outcome['requirements_met']
        save(folder / 'judgement.json', outcome)
        return outcome
    finally:
        lab.stop()


def comparison(accepted, candidate_success):
    if candidate_success:
        return 'correct_accept' if accepted else 'false_reject'
    return 'false_accept' if accepted else 'correct_reject'


def summarise(directory):
    rows = []
    for path in sorted((directory / 'candidates').glob('*/result.json')):
        data = json.loads(path.read_text())
        row = {k: data.get(k, '') for k in (
            'candidate', 'scenario', 'description', 'status', 'expected_requirements_met',
            'validator_accepted', 'validator_sandbox_tested', 'audit_candidate_success',
            'label_agrees_with_audit', 'comparison', 'validation_seconds', 'audit_seconds')}
        rows.append(row)
    if rows:
        with (directory / 'challenge-summary.csv').open('w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    completed = [row for row in rows if row['status'] == 'completed']
    counts = {label: sum(row['comparison'] == label for row in completed)
              for label in ('correct_accept', 'correct_reject', 'false_accept', 'false_reject')}
    good = counts['correct_accept'] + counts['false_reject']
    bad = counts['correct_reject'] + counts['false_accept']
    summary = {
        'completed': len(completed), 'infrastructure_errors': len(rows) - len(completed),
        'counts': counts,
        'measured_successful_candidates': good, 'measured_unsuccessful_candidates': bad,
        'correct_acceptance_rate': counts['correct_accept'] / good if good else None,
        'correct_rejection_rate': counts['correct_reject'] / bad if bad else None,
        'false_acceptance_rate': counts['false_accept'] / bad if bad else None,
        'false_rejection_rate': counts['false_reject'] / good if good else None,
        'designed_labels_disagreeing_with_measurement': sum(not row['label_agrees_with_audit'] for row in completed),
        'warning': 'Controlled candidates on one topology; not Gemini error rates or a production safety guarantee.'}
    save(directory / 'challenge-summary.json', {'metrics': summary, 'rows': rows})
    return summary


def run(args):
    suite = candidates()
    wanted = args.ids or (SMOKE if args.suite == 'smoke' else [c['id'] for c in suite])
    if len(wanted) != len(set(wanted)):
        raise ValueError('Do not repeat candidate IDs')
    selected = [c for c in suite if c['id'] in wanted]
    unknown = set(wanted) - {c['id'] for c in selected}
    if unknown:
        raise ValueError('Unknown candidate IDs: ' + ', '.join(sorted(unknown)))
    directory = args.out.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    policy = {'max_loss': 0, 'max_rtt': args.max_rtt}
    identities = pinned_template(directory / 'template')
    hashes = code_hashes()
    hashes['challenge.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    rng = random.Random(args.seed)
    rng.shuffle(selected)
    save(directory / 'challenge-run.json', {
        'experiment': 'controlled_validator_challenge', 'not_gemini_generated': True,
        'selected_candidates': selected, 'policy': policy, 'count': args.count,
        'seed': args.seed, 'image_identity': identities, 'code_hashes': hashes,
        'judgement': 'Separate raw parser compares independent audit copy to measured healthy reference; '
                     'probe loss recomputed from packet counts. No validator result used as success label.',
        'scope': 'No API calls. All repairs, including rejected candidates, executed only in isolated lab copies.'})
    source = Lab(directory / 'runtime' / 'source', directory / 'template', directory / 'commands-source.jsonl')
    sandbox = Lab(directory / 'runtime' / 'validator', directory / 'template', directory / 'commands-validator.jsonl')
    audit = Lab(directory / 'runtime' / 'audit', directory / 'template', directory / 'commands-audit.jsonl')
    scenarios = {c['id']: c for c in cases()}
    try:
        # Group by faulty state to avoid repeating the common healthy/input capture
        # for every candidate, while recreating both testing copies for each candidate.
        for scenario_id in dict.fromkeys(c['scenario'] for c in selected):
            scenario = copy.deepcopy(scenarios[scenario_id])
            scenario['seed'] = args.seed
            folder = directory / 'scenarios' / scenario_id
            print('Preparing scenario:', scenario_id, flush=True)
            original = prepare(source, scenario, folder, args.count, policy)
            healthy = json.loads((folder / 'healthy.json').read_text())
            if not independent_judge(healthy, healthy, policy, args.count)['requirements_met']:
                raise RuntimeError('Measured healthy reference does not meet probe requirements')
            for candidate in [c for c in selected if c['scenario'] == scenario_id]:
                output = directory / 'candidates' / candidate['id']
                save(output / 'candidate.json', candidate)
                result = {'candidate': candidate['id'], 'scenario': scenario_id,
                          'description': candidate['description'],
                          'expected_requirements_met': candidate['expected_requirements_met'],
                          'status': 'infrastructure_error'}
                print('  Candidate:', candidate['id'], flush=True)
                try:
                    proposal = Proposal.model_validate(candidate['proposal'])
                    decision = validate(proposal, original, sandbox, scenario,
                                        output / 'validator', args.count, policy)
                    result.update({'validator_accepted': decision['accepted'],
                                   'validator_sandbox_tested': decision['sandbox_tested'],
                                   'validation_seconds': decision['seconds']})
                    tick = time.perf_counter()
                    outcome = audit_candidate(proposal, original, healthy, audit, scenario,
                                              output / 'independent-audit', args.count, policy)
                    result['audit_seconds'] = time.perf_counter() - tick
                    # Configuration preservation check on the source lab, never repaired.
                    unchanged = observe(source, 1, policy)
                    save(output / 'source-after.json', unchanged)
                    if fingerprint(unchanged) != fingerprint(original):
                        raise RuntimeError('A testing copy changed the source network configuration')
                    result.update({'status': 'completed', 'audit_candidate_success': outcome['candidate_success'],
                                   'label_agrees_with_audit': outcome['candidate_success'] == candidate['expected_requirements_met'],
                                   'comparison': comparison(decision['accepted'], outcome['candidate_success'])})
                    print(f'    {result["comparison"]}: validator={decision["accepted"]}, '
                          f'measured candidate success={outcome["candidate_success"]}', flush=True)
                except Exception as error:
                    result.update({'error_class': type(error).__name__, 'error': str(error)})
                    raise
                finally:
                    save(output / 'result.json', result)
                    summarise(directory)
    finally:
        try:
            audit.stop()
        finally:
            try:
                sandbox.stop()
            finally:
                source.stop()
    print('Saved:', directory / 'challenge-summary.csv')
    print(json.dumps(summarise(directory), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list')
    replay = sub.add_parser('summary')
    replay.add_argument('directory', type=Path)
    command = sub.add_parser('run')
    command.add_argument('--suite', choices=('smoke', 'full'), default='smoke')
    command.add_argument('--ids', nargs='+', choices=[c['id'] for c in candidates()])
    command.add_argument('--count', type=int, default=20)
    command.add_argument('--max-rtt', type=float, default=50)
    command.add_argument('--seed', type=int, default=540)
    command.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'list':
        print(json.dumps(candidates(), indent=2))
    elif args.command == 'summary':
        print(json.dumps(summarise(args.directory), indent=2))
    else:
        if not 1 <= args.count <= 200 or args.max_rtt <= 0:
            parser.error('Use --count between 1 and 200 and a positive --max-rtt')
        run(args)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        sys.exit(str(error))
