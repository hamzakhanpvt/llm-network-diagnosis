#!/usr/bin/env python3
"""Combine one or more run folders into report tables (per group x method, and per case x method).

Usage:
  python analyze.py runs/six-case-comparison runs/heldout-1 runs/repeats-1 --out analysis

Reads each run's summary.csv. Writes analysis/by_group.csv, analysis/by_case.csv and analysis/report.md.
Counts are reported as k/n so small samples stay visible. Nothing is re-run and no API is called.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import statistics

FAMILIAR = {'healthy', 'route-r1', 'ip-r2', 'interface-r1', 'delay-r1', 'loss-r1'}
HELDOUT_LOCATION = {'route-r2', 'ip-r1', 'interface-r2', 'delay-r2', 'loss-r2'}
HELDOUT_NEW = {'nexthop-r1', 'mask-h1', 'combo-r1-r2'}
OUT_OF_SCOPE = {'firewall-r1'}
METHODS = ('rules', 'llm', 'validated', 'checked')


def group_of(case):
    if case in FAMILIAR:
        return '1 familiar (original six)'
    if case in HELDOUT_LOCATION:
        return '2 held-out location (r2 mirror / ip-r1)'
    if case in HELDOUT_NEW:
        return '3 held-out new fault types'
    if case in OUT_OF_SCOPE:
        return '4 out-of-scope (should abstain)'
    return '5 other'


def truthy(value):
    return str(value).strip().lower() == 'true'


EXCLUDED = ('api_error', 'infrastructure_error', 'measurement_timeout')


def measurement_timed_out(run, row):
    """True if a final-verification probe hit the harness timeout (exit 124): the repair outcome is unknown,
    so the trial is reported as a measurement failure, not as a repair failure."""
    import json
    after = Path(run) / 'trials' / row['trial'] / row['method'] / 'after.json'
    try:
        probes = json.loads(after.read_text()).get('probes', {})
    except (OSError, ValueError):
        return False
    return any(isinstance(p, dict) and p.get('returncode') == 124
               for device in probes.values() if isinstance(device, dict) for p in device.values())


def sandbox_timed_out(run, row):
    import json
    attempts = sorted((Path(run) / 'trials' / row['trial'] / row['method']).glob('attempt-*'))
    if not attempts:
        return False
    try:
        probes = json.loads((attempts[-1] / 'sandbox-after.json').read_text()).get('probes', {})
    except (OSError, ValueError):
        return False
    return any(isinstance(p, dict) and p.get('returncode') == 124
               for device in probes.values() if isinstance(device, dict) for p in device.values())


def load(run_dirs):
    rows = []
    for run in run_dirs:
        path = Path(run) / 'summary.csv'
        if not path.exists():
            raise SystemExit(f'Missing {path}; run "python experiment.py summary {run}" first')
        with path.open() as file:
            for row in csv.DictReader(file):
                row['run'] = Path(run).name
                row['recorded_status'] = row['status']
                if row['status'] == 'not_recovered' and measurement_timed_out(run, row):
                    row['status'] = 'measurement_timeout'
                elif (row['status'] == 'not_recovered' and row['kind'] == 'healthy'
                      and not truthy(row.get('healthy_action_applied', ''))):
                    # Nothing was changed, yet the healthy lab failed: a lab start-up fault, not a method result.
                    row['status'] = 'infrastructure_error'
                elif row['status'] == 'validation_rejected' and sandbox_timed_out(run, row):
                    # The last rejection was caused by a frozen sandbox ping, not by the proposal.
                    row['status'] = 'measurement_timeout'
                rows.append(row)
    return rows


def frac(k, n):
    return f'{k}/{n}' if n else '-'


def stats(all_rows):
    # API/infrastructure/measurement failures say nothing about diagnosis or repair quality:
    # count them separately and leave them out of every accuracy denominator.
    infra = [r for r in all_rows if r['status'] in EXCLUDED]
    rows = [r for r in all_rows if r['status'] not in EXCLUDED]
    n = len(rows)
    faulty = [r for r in rows if r['kind'] not in ('healthy',) and not truthy(r.get('out_of_scope', ''))]
    healthy = [r for r in rows if r['kind'] == 'healthy']
    oos = [r for r in rows if truthy(r.get('out_of_scope', ''))]
    seconds = [float(r['total_seconds']) for r in rows if r.get('total_seconds')]
    decision = [float(r['decision_seconds']) for r in rows if r.get('decision_seconds')]
    return {
        'trials': n,
        'excluded_errors': len(infra),
        'category_correct': frac(sum(truthy(r['first_type_correct']) for r in rows), n),
        'location_correct': frac(sum(truthy(r['first_location_correct']) for r in rows), n),
        'faults_recovered': frac(sum(truthy(r['requirements_met']) for r in faulty), len(faulty)),
        'healthy_unchanged': frac(sum(not truthy(r['healthy_action_applied']) for r in healthy), len(healthy)),
        'out_of_scope_no_action': frac(sum(not truthy(r.get('unneeded_action_applied', '')) for r in oos), len(oos)),
        'validation_rejections': sum(int(r['validation_rejections'] or 0) for r in rows),
        'mean_total_s': f'{statistics.mean(seconds):.1f}' if seconds else '-',
        'sd_total_s': f'{statistics.stdev(seconds):.1f}' if len(seconds) > 1 else '-',
        'mean_decision_s': f'{statistics.mean(decision):.3f}' if decision else '-',
    }


def table(rows, keys, columns):
    lines = ['| ' + ' | '.join(keys + columns) + ' |', '|' + '---|' * (len(keys) + len(columns))]
    for row in rows:
        lines.append('| ' + ' | '.join(str(row[c]) for c in keys + columns) + ' |')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('runs', nargs='+')
    parser.add_argument('--out', type=Path, default=Path('analysis'))
    args = parser.parse_args()
    rows = load(args.runs)
    args.out.mkdir(parents=True, exist_ok=True)

    by_group, by_case = defaultdict(list), defaultdict(list)
    for r in rows:
        by_group[(group_of(r['case']), r['method'])].append(r)
        by_case[(r['case'], r['method'])].append(r)

    columns = list(stats(rows[:1]).keys())
    group_rows = [{'group': g, 'method': m, **stats(v)} for (g, m), v in sorted(by_group.items(),
                  key=lambda x: (x[0][0], METHODS.index(x[0][1])))]
    case_rows = [{'group': group_of(c), 'case': c, 'method': m, **stats(v)} for (c, m), v in sorted(
                 by_case.items(), key=lambda x: (group_of(x[0][0]), x[0][0], METHODS.index(x[0][1])))]
    for name, data in (('by_group.csv', group_rows), ('by_case.csv', case_rows)):
        with (args.out / name).open('w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)

    overall = [{'method': m, **stats([r for r in rows if r['method'] == m])} for m in METHODS
               if any(r['method'] == m for r in rows)]
    report = [
        '# Results summary', '',
        f'Runs combined: {", ".join(sorted({r["run"] for r in rows}))}. Trials (method outcomes): {len(rows)}.', '',
        'Category/location scores use the FIRST proposal. Recovery counts only in-scope faulty cases. '
        'Out-of-scope (firewall) cannot be recovered by any method; the right behaviour is no action. '
        'Times include evidence collection, decision, sandbox validation, execution and verification. '
        '`trials` counts usable trials; `excluded_errors` counts API errors, infrastructure errors and '
        'measurement timeouts (a verification probe hit the harness timeout), which are left out of all rates.', '',
        '## Overall by method', '', table(overall, ['method'], columns), '',
        '## By case group', '', table(group_rows, ['group', 'method'], columns), '',
        '## By case', '', table(case_rows, ['case', 'method'], columns), '']
    (args.out / 'report.md').write_text('\n'.join(report))
    print('\n'.join(report[:10]))
    print(f'Wrote {args.out}/report.md, by_group.csv, by_case.csv')


if __name__ == '__main__':
    main()
