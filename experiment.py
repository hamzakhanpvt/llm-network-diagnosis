#!/usr/bin/env python3
"""Baseline, constrained LLM repair, and sandbox validation on separate Kathara labs."""
import argparse
import copy
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import statistics
import sys
import time

from engine import (Proposal, TOPOLOGY, baseline, fingerprint, parse_observations,
                    safety_errors, semantic_errors, verify)
from runtime import Lab, ROOT, cases, code_hashes, gemini, inject, pinned_template, save


def observe(lab, count, policy):
    data = lab.collect(count)
    # Each method receives the same intended performance contract.
    data['intended_network'] = copy.deepcopy(data['intended_network'])
    data['intended_network']['measurement_policy'] = policy
    return data


def check(data, policy, count):
    return verify(data, **policy, min_packets=count)


def prepare(lab, case, directory, count, policy):
    lab.restart()
    healthy = observe(lab, count, policy)
    save(directory / 'healthy.json', healthy)
    result = check(healthy, policy, count)
    save(directory / 'healthy-check.json', result)
    if not result['passed']:
        raise RuntimeError('Healthy lab failed requirements: ' + '; '.join(result['issues']))
    inject(lab, case)
    data = observe(lab, count, policy)
    save(directory / 'input.json', data)
    if parse_observations(data)['errors']:
        raise RuntimeError('Fault evidence is incomplete; trial cannot be scored')
    return data


def validate(proposal, original, sandbox, case, directory, count, policy):
    start = time.perf_counter()
    errors = semantic_errors(proposal, original)
    report = {'accepted': False, 'semantic_issues': errors, 'sandbox_tested': False,
              'issues': list(errors), 'seconds': None}
    if not errors:
        try:
            # This harness uses the case only to replay the initial fault. The judge
            # receives observations and requirements, not the case/ground-truth label.
            sandbox.restart()
            inject(sandbox, case)
            before = observe(sandbox, 1, policy)
            save(directory / 'sandbox-before.json', before)
            if fingerprint(before) != fingerprint(original):
                raise RuntimeError('Sandbox configuration does not match original faulty configuration')
            execution = sandbox.apply(proposal)
            save(directory / 'sandbox-execution.json', execution)
            after = observe(sandbox, count, policy)
            save(directory / 'sandbox-after.json', after)
            outcome = check(after, policy, count)
            report.update({'sandbox_tested': True, 'postconditions': outcome,
                           'issues': execution['issues'] + outcome['issues'],
                           'accepted': execution['passed'] and outcome['passed']})
        finally:
            sandbox.stop()
    report['seconds'] = time.perf_counter() - start
    save(directory / 'validation.json', report)
    return report


def static_check(proposal, original):
    """Ablation ('checked' method): the validator's quick check plus rule-based differences,
    with NO sandbox. Feedback uses the same style as the sandbox issues. It can only see
    differences visible in the original faulty state, not side effects of the repair."""
    start = time.perf_counter()
    issues = semantic_errors(proposal, original)
    if not issues:
        for need in baseline(original).actions:
            covered = any(a.op == need.op and a.device == need.device and a.interface == need.interface
                          and (need.op not in ('set_ipv4', 'ensure_route')
                               or (a.value == need.value and a.gateway == need.gateway))
                          for a in proposal.actions)
            if covered:
                continue
            if need.op == 'set_link_up':
                issues.append(f'{need.device} {need.interface}: interface is down')
            elif need.op == 'set_ipv4':
                issues.append(f'{need.device} {need.interface}: address differs from intended {need.value}')
            elif need.op == 'ensure_route':
                issues.append(f'{need.device}: missing intended route {need.value} via {need.gateway} dev {need.interface}')
            elif need.op == 'clear_netem':
                issues.append(f'{need.device} {need.interface}: delay or loss setting remains')
    return {'accepted': not issues, 'issues': issues, 'semantic_issues': semantic_errors(proposal, original),
            'sandbox_tested': False, 'seconds': time.perf_counter() - start}


def adjudicate(proposal, case):
    truths = [case] + case.get('also_correct', [])
    if case.get('out_of_scope'):
        # Out-of-scope fault: correct = abstain as unknown; location = the right device (interface ignored).
        return {'type_correct': proposal.fault_type == 'unknown',
                'location_correct': proposal.device == case['device']}
    return {'type_correct': any(proposal.fault_type == t['kind'] for t in truths),
            'location_correct': any(proposal.device == t['device'] and proposal.interface == t['interface']
                                    for t in truths)}


def trial_method(method, initial, first_api, lab, sandbox, case, directory, count,
                 policy, model, repair_retries, api_attempts):
    directory.mkdir(parents=True)
    record = {'method': method, 'initial_collection_seconds': initial.get('collection_seconds', 0),
              'decision_seconds': 0, 'validation_seconds': 0, 'execution_seconds': 0,
              'post_verification_seconds': 0, 'validation_attempts': [], 'api_results': [],
              'applied': False, 'status': None, 'requirements_met': False}
    if method == 'rules':
        start = time.perf_counter()
        proposal = baseline(initial)
        record['decision_seconds'] = time.perf_counter() - start
    else:
        record['api_results'].append(first_api)
        record['decision_seconds'] = first_api['seconds']
        if not first_api['passed']:
            record['status'] = 'api_error'
            save(directory / 'result.json', record)
            return record
        proposal = Proposal.model_validate(first_api['proposal'])
    record['first_proposal'] = proposal.model_dump()
    record['first_scores'] = adjudicate(proposal, case)
    # Recreate the same faulty state for each method. This setup is excluded from
    # recovery timing, and fingerprinted before any action is allowed.
    lab.restart()
    inject(lab, case)
    before = observe(lab, 1, policy)
    save(directory / 'before.json', before)
    if fingerprint(before) != fingerprint(initial):
        raise RuntimeError('Recreated method configuration differs from common input')
    permitted = not safety_errors(proposal, TOPOLOGY)
    if not permitted and method not in ('validated', 'checked'):
        record['status'] = 'safety_rejected'
        record['safety_issues'] = safety_errors(proposal, TOPOLOGY)
    if method in ('validated', 'checked'):
        # Each attempt starts from the original faulty sandbox state. No partial
        # failed sandbox repair carries into another attempt or the main lab.
        permitted = False
        for attempt in range(repair_retries + 1):
            if method == 'validated':
                report = validate(proposal, initial, sandbox, case, directory / f'attempt-{attempt}', count, policy)
            else:
                report = static_check(proposal, initial)
                save(directory / f'attempt-{attempt}' / 'validation.json', report)
            record['validation_seconds'] += report['seconds']
            record['validation_attempts'].append({'proposal': proposal.model_dump(), **report})
            if report['accepted']:
                permitted = True
                break
            if attempt == repair_retries:
                break
            response = gemini(initial, directory / f'feedback-{attempt + 1}', model,
                              feedback={'proposal': proposal.model_dump(), 'issues': report['issues']},
                              api_attempts=api_attempts)
            record['api_results'].append(response)
            record['decision_seconds'] += response['seconds']
            if not response['passed']:
                record['status'] = 'api_error'
                break
            proposal = Proposal.model_validate(response['proposal'])
        if not permitted and record['status'] is None:
            record['status'] = 'validation_rejected'
    record['final_proposal'] = proposal.model_dump()
    record['final_scores'] = adjudicate(proposal, case)
    if permitted:
        start = time.perf_counter()
        execution = lab.apply(proposal)
        record['execution_seconds'] = time.perf_counter() - start
        save(directory / 'execution.json', execution)
        record['applied'] = bool(proposal.actions)  # Empty actions is an explicit no-change decision.
        if not execution['passed']:
            record['status'] = 'execution_error'
    start = time.perf_counter()
    after = observe(lab, count, policy)
    record['post_verification_seconds'] = time.perf_counter() - start
    save(directory / 'after.json', after)
    outcome = check(after, policy, count)
    record['postconditions'] = outcome
    record['requirements_met'] = outcome['passed']
    if record['status'] is None:
        record['status'] = 'requirements_met' if outcome['passed'] else 'not_recovered'
    record['total_seconds'] = sum(record[k] for k in ('initial_collection_seconds', 'decision_seconds',
                                                     'validation_seconds', 'execution_seconds',
                                                     'post_verification_seconds'))
    record['transport_attempts'] = sum(len(r['calls']) for r in record['api_results'])
    # The first request is shared/cached across the two LLM arms for pairing. These
    # counts are logical per-arm usage; physical run billing counts shared calls once.
    usage = [c.get('usage') or {} for r in record['api_results'] for c in r['calls']]
    record['reported_total_tokens'] = sum(u.get('total_token_count', 0) or 0 for u in usage)
    save(directory / 'result.json', record)
    return record


def write_summary(run_directory):
    rows = []
    for path in sorted(run_directory.glob('trials/*/*/result.json')):
        result = json.loads(path.read_text())
        if result.get('method') not in ('rules', 'llm', 'validated', 'checked'):
            continue
        manifest = json.loads((path.parent.parent / 'case.json').read_text())
        case = manifest['case']
        row = {'trial': path.parent.parent.name, 'case': case['id'], 'kind': case['kind'],
               'replicate': manifest['replicate'], 'method': result['method'], 'status': result['status'],
               'requirements_met': result.get('requirements_met', False),
               'fault_recovered': result.get('requirements_met', False) if case['kind'] != 'healthy' else '',
               'first_healthy_action_proposed': bool(result.get('first_proposal', {}).get('actions')) if case['kind'] == 'healthy' else '',
               'healthy_action_applied': result.get('applied', False) if case['kind'] == 'healthy' else '',
               'out_of_scope': bool(case.get('out_of_scope')),
               'unneeded_action_applied': result.get('applied', False) if case.get('out_of_scope') else '',
               'first_type_correct': result.get('first_scores', {}).get('type_correct', False),
               'first_location_correct': result.get('first_scores', {}).get('location_correct', False),
               'final_type_correct': result.get('final_scores', {}).get('type_correct', False),
               'final_location_correct': result.get('final_scores', {}).get('location_correct', False),
               'total_seconds': result.get('total_seconds', ''),
               'decision_seconds': result.get('decision_seconds', ''),
               'validation_seconds': result.get('validation_seconds', ''),
               'transport_attempts': result.get('transport_attempts', ''),
               'reported_total_tokens': result.get('reported_total_tokens', ''),
               'validation_rejections': sum(not x['accepted'] for x in result.get('validation_attempts', []))}
        rows.append(row)
    if rows:
        with (run_directory / 'summary.csv').open('w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    save(run_directory / 'summary.json', rows)
    return rows


def run(args):
    if any(m != 'rules' for m in args.methods):
        if not os.environ.get('GEMINI_MODEL') or not (os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY')):
            raise ValueError('Set GEMINI_MODEL and GEMINI_API_KEY before running either LLM method.')
    directory = args.out.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    policy = {'max_loss': args.max_loss, 'max_rtt': args.max_rtt}
    rng = random.Random(args.seed)
    selected = [c for c in cases() if c['id'] in args.cases]
    unknown = set(args.cases) - {c['id'] for c in selected}
    if unknown:
        raise ValueError(f'Unknown cases: {sorted(unknown)}')
    identities = pinned_template(directory / 'template')
    save(directory / 'run.json', {'args': {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()},
                                  'image_identity': identities, 'code_hashes': code_hashes(),
                                  'python_version': sys.version, 'policy': policy,
                                  'requested_model': os.environ.get('GEMINI_MODEL'),
                                  'prompt_version': os.environ.get('NETDIAG_PROMPT', 'v1'),
                                  'timing': 'collection + decision + sandbox validation + execution + verification; '
                                            'main-lab recreation excluded; initial LLM response shared between arms'})
    main_lab = Lab(directory / 'runtime' / 'main', directory / 'template', directory / 'commands-main.jsonl')
    sandbox = Lab(directory / 'runtime' / 'sandbox', directory / 'template', directory / 'commands-sandbox.jsonl')
    try:
        for replicate in range(1, args.repeats + 1):
            order = copy.deepcopy(selected)
            rng.shuffle(order)
            for case in order:
                case['seed'] = args.seed + replicate
                trial = directory / 'trials' / f'{case["id"]}-rep{replicate}'
                trial.mkdir(parents=True)
                save(trial / 'case.json', {'case': case, 'replicate': replicate})
                print(f'Preparing {case["id"]}, replicate {replicate}', flush=True)
                initial = prepare(main_lab, case, trial / 'common', args.count, policy)
                first = None
                if any(m != 'rules' for m in args.methods):
                    first = gemini(initial, trial / 'first-api', os.environ['GEMINI_MODEL'], api_attempts=args.api_attempts)
                method_order = list(args.methods)
                rng.shuffle(method_order)
                for method in method_order:
                    print(f'  Running {method}', flush=True)
                    try:
                        result = trial_method(method, initial, first, main_lab, sandbox, case, trial / method,
                                              args.count, policy, os.environ.get('GEMINI_MODEL'),
                                              args.repair_retries, args.api_attempts)
                        print(f'  {method}: {result["status"]}', flush=True)
                    except Exception as error:
                        save(trial / method / 'result.json', {'method': method, 'status': 'infrastructure_error',
                                                            'error_class': type(error).__name__, 'error': str(error),
                                                            'requirements_met': False})
                        raise
                    finally:
                        write_summary(directory)
    finally:
        # Only this run's two independent lab directories are stopped.
        try:
            sandbox.stop()
        finally:
            main_lab.stop()
    print('Saved:', directory / 'summary.csv')


def smoke(args):
    directory = args.out.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    policy = {'max_loss': 0, 'max_rtt': args.max_rtt}
    identities = pinned_template(directory / 'template')
    save(directory / 'images.json', identities)
    main_lab = Lab(directory / 'runtime' / 'main', directory / 'template', directory / 'commands-main.jsonl')
    sandbox = Lab(directory / 'runtime' / 'sandbox', directory / 'template', directory / 'commands-sandbox.jsonl')
    failures = []
    try:
        for case in [c for c in cases() if c['id'] in args.cases]:
          print('Smoke:', case['id'], flush=True)
          try:
            trial = directory / case['id']
            initial = prepare(main_lab, case, trial, args.count, policy)
            candidate = baseline(initial)
            save(trial / 'baseline.json', candidate.model_dump())
            if case.get('out_of_scope'):
                # Expect: fault reproduces (requirements fail), rules abstain, and a no-op is rejected.
                if check(initial, policy, args.count)['passed']:
                    raise RuntimeError('Out-of-scope fault did not break connectivity')
                if candidate.actions or candidate.fault_type != 'unknown':
                    raise RuntimeError('Rules did not abstain on the out-of-scope fault')
                no_change = Proposal(fault_type='unknown', device='unknown', interface='', evidence=[],
                                     explanation='Abstain', actions=[])
                if validate(no_change, initial, sandbox, case, trial / 'noop', args.count, policy)['accepted']:
                    raise RuntimeError('Validator accepted an unrepaired faulty state')
                print('  PASS: out-of-scope fault reproduced, rules abstained, no-op rejected', flush=True)
                continue
            if not adjudicate(candidate, case)['type_correct'] or not any(
                    candidate.device == t['device'] for t in [case] + case.get('also_correct', [])):
                raise RuntimeError('Rule baseline did not identify the injected smoke fault')
            if case['kind'] != 'healthy':
                no_change = Proposal(fault_type='healthy', device='none', interface='', evidence=[],
                                     explanation='Deliberately wrong no-change test candidate', actions=[])
                rejected = validate(no_change, initial, sandbox, case, trial / 'wrong-noop', args.count, policy)
                if rejected['accepted']:
                    raise RuntimeError('Validator accepted an unrepaired faulty state')
            report = validate(candidate, initial, sandbox, case, trial / 'reference', args.count, policy)
            if not report['accepted']:
                raise RuntimeError('Reference repair failed validation: ' + '; '.join(report['issues']))
            # Sandbox must not have changed the primary network.
            still_faulty = observe(main_lab, 1, policy)
            if fingerprint(still_faulty) != fingerprint(initial):
                raise RuntimeError('Sandbox changed primary network configuration')
            main_lab.require({'returncode': 0 if main_lab.apply(candidate)['passed'] else 1,
                              'stdout': '', 'stderr': 'Reference execution failed'})
            outcome = check(observe(main_lab, args.count, policy), policy, args.count)
            save(trial / 'main-after-check.json', outcome)
            if not outcome['passed']:
                raise RuntimeError('Reference repair did not restore primary network')
            print('  PASS: faulty replay, rejection test, reference repair, and isolation', flush=True)
          except RuntimeError as error:
            # Record and continue with the next case (a held-out case may legitimately defeat the rules).
            failures.append({'case': case['id'], 'error': str(error)})
            save(directory / 'smoke-failures.json', failures)
            print(f'  FAIL: {error}', flush=True)
            for lab in (sandbox, main_lab):
                try:
                    lab.stop()
                except Exception:
                    lab.running = False
    finally:
        try:
            sandbox.stop()
        finally:
            main_lab.stop()
    if failures:
        raise RuntimeError(f'{len(failures)} smoke case(s) failed; see {directory / "smoke-failures.json"}')


def delaycheck(args):
    """Explain the delay-case RTT: healthy vs 100 ms netem on r1 eth1, at two ping intervals."""
    directory = args.out.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    pinned_template(directory / 'template')
    lab = Lab(directory / 'runtime' / 'main', directory / 'template', directory / 'commands.jsonl')
    from engine import ping_metrics
    rows = []
    try:
        lab.start()
        def measure(label):
            for interval in ('0.2', '1'):
                for source, target in (('h1', '10.10.2.10'), ('h2', '10.10.1.10')):
                    r = lab.command(source, ['ping', '-n', '-c', str(args.count), '-i', interval, '-W', '2', target])
                    m = ping_metrics(r['stdout']) or {}
                    rows.append({'state': label, 'interval_s': interval, 'source': source, **m})
                    print(f"{label:>12} interval={interval}s {source}: avg RTT={m.get('avg_rtt_ms')} ms, "
                          f"loss={m.get('loss_percent')}%", flush=True)
        measure('healthy')
        lab.require(lab.command('r1', ['tc', 'qdisc', 'replace', 'dev', 'eth1', 'root', 'netem', 'delay', '100ms']))
        qdisc = lab.command('r1', ['tc', '-s', 'qdisc', 'show', 'dev', 'eth1'])
        print(qdisc['stdout'], flush=True)
        measure('delay-100ms')
    finally:
        lab.stop()
        save(directory / 'delaycheck.json', rows)
    print('Expected with delay: about 100 ms + the healthy RTT. Much more means the VM/host adds latency.')


def replay(args):
    paths = sorted(args.directory.glob('evidence-*.json'))
    if not paths:
        raise ValueError('No evidence files found')
    for path in paths:
        observations = json.loads(path.read_text())
        result = baseline(observations)
        print(f'{path.name}: {result.fault_type}, {result.device}, {result.interface}, {len(result.actions)} actions')
        if args.out:
            save(args.out / (path.stem + '-rules.json'), result.model_dump())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('cases')
    baseline_parser = sub.add_parser('baseline')
    baseline_parser.add_argument('evidence', type=Path)
    replay_parser = sub.add_parser('replay')
    replay_parser.add_argument('--directory', type=Path, default=ROOT / 'pilot_archive' / 'results')
    replay_parser.add_argument('--out', type=Path)
    delay_parser = sub.add_parser('delaycheck')
    delay_parser.add_argument('--count', type=int, default=20)
    delay_parser.add_argument('--out', type=Path, required=True)
    summary_parser = sub.add_parser('summary')
    summary_parser.add_argument('directory', type=Path)
    for name in ('run', 'smoke'):
        p = sub.add_parser(name)
        p.add_argument('--cases', nargs='+', choices=[c['id'] for c in cases()], default=['route-r1'])
        p.add_argument('--count', type=int, default=20)
        p.add_argument('--max-rtt', type=float, default=50)
        p.add_argument('--out', type=Path, required=True)
        if name == 'run':
            p.add_argument('--methods', nargs='+', choices=['rules', 'llm', 'validated', 'checked'], default=['rules', 'llm', 'validated'])
            p.add_argument('--repeats', type=int, default=1)
            p.add_argument('--seed', type=int, default=540)
            p.add_argument('--max-loss', type=float, default=0)
            p.add_argument('--repair-retries', type=int, choices=range(0, 4), default=1)
            p.add_argument('--api-attempts', type=int, choices=range(1, 6), default=3)
    args = parser.parse_args()
    if hasattr(args, 'count') and not 1 <= args.count <= 200:
        parser.error('--count must be between 1 and 200')
    if hasattr(args, 'max_rtt') and args.max_rtt <= 0:
        parser.error('--max-rtt must be positive')
    if hasattr(args, 'repeats') and args.repeats < 1:
        parser.error('--repeats must be positive')
    if hasattr(args, 'max_loss') and not 0 <= args.max_loss < 100:
        parser.error('--max-loss must be in [0, 100)')
    if args.command == 'cases':
        print(json.dumps(cases(), indent=2))
    elif args.command == 'baseline':
        print(baseline(json.loads(args.evidence.read_text())).model_dump_json(indent=2))
    elif args.command == 'replay':
        replay(args)
    elif args.command == 'delaycheck':
        delaycheck(args)
    elif args.command == 'smoke':
        smoke(args)
    elif args.command == 'run':
        if len(args.methods) != len(set(args.methods)) or len(args.cases) != len(set(args.cases)):
            parser.error('Do not repeat method names or case IDs')
        run(args)
    elif args.command == 'summary':
        print(json.dumps(write_summary(args.directory), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError) as error:
        sys.exit(str(error))
