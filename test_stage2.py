"""Offline tests using real uploaded observations and mocked lab/API boundaries."""
import argparse
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import engine
import experiment
import runtime

FIXTURES = Path(__file__).parent / 'pilot_archive' / 'results'
PILOTS = {
    'healthy': '1795323748129497574', 'route': '1795325365346534138',
    'ip': '1795326381239919818', 'interface': '1795326748801906912',
    'delay': '1795327402787604530', 'loss': '1795328088633553610'}


def fixture(kind):
    return json.loads((FIXTURES / f'evidence-{PILOTS[kind]}.json').read_text())


def record(observations, device, command):
    return next(r for r in observations['devices'][device] if r['command'] == command)


def rewrite(observations, device, command, transform):
    r = record(observations, device, command)
    data = json.loads(r['stdout'])
    transform(data)
    r['stdout'] = json.dumps(data)


class RulesTests(unittest.TestCase):
    def test_real_pilot_categories_and_locations(self):
        for kind in PILOTS:
            with self.subTest(kind=kind):
                proposal = engine.baseline(fixture(kind))
                self.assertEqual(proposal.fault_type, kind)
                self.assertEqual(proposal.device, 'none' if kind == 'healthy' else 'r2' if kind == 'ip' else 'r1')

    def test_interface_repair_includes_route_without_hiding_in_executor(self):
        proposal = engine.baseline(fixture('interface'))
        self.assertEqual([a.op for a in proposal.actions], ['set_link_up', 'ensure_route'])

    def test_ip_case_return_route_is_present(self):
        row = record(fixture('ip'), 'r2', 'ip -j route show')
        self.assertTrue(any(r.get('dst') == '10.10.1.0/24' and r.get('gateway') == '10.10.12.1'
                            for r in json.loads(row['stdout'])))
        self.assertEqual([a.op for a in engine.baseline(fixture('ip')).actions], ['set_ipv4'])

    def test_symmetric_fault_on_other_router(self):
        data = fixture('healthy')
        rewrite(data, 'r2', 'ip -j route show', lambda rows: rows.remove(next(r for r in rows if r.get('dst') == '10.10.1.0/24')))
        result = engine.baseline(data)
        self.assertEqual((result.fault_type, result.device, result.interface), ('route', 'r2', 'eth0'))

    def test_unknown_on_incomplete_observations(self):
        data = fixture('healthy')
        data['devices']['r1'] = []
        self.assertEqual(engine.baseline(data).fault_type, 'unknown')
        self.assertFalse(engine.verify(data)['passed'])

    def test_healthy_post_repair_files(self):
        for number in ['1795325888196790236', '1795326598811440320', '1795327165746687993',
                       '1795327793975340923', '1795328482343871035']:
            with self.subTest(number=number):
                data = json.loads((FIXTURES / f'evidence-{number}.json').read_text())
                self.assertTrue(engine.verify(data)['passed'])


class ValidationTests(unittest.TestCase):
    def test_gemini_schema_has_no_unsupported_fields_and_preserves_action_constraints(self):
        schema = engine.gemini_schema()
        text = json.dumps(schema)
        for forbidden in ('additionalProperties', 'additional_properties', '$defs', '$ref'):
            self.assertNotIn(forbidden, text)
        actions = schema['properties']['actions']
        self.assertEqual(actions['maxItems'], 8)
        self.assertEqual(set(actions['items']['required']), {'op', 'device', 'interface', 'value', 'gateway'})
        self.assertIn('ensure_route', actions['items']['properties']['op']['enum'])

    def test_local_validation_still_rejects_extra_fields(self):
        data = engine.baseline(fixture('route')).model_dump()
        data['unexpected'] = 'not permitted'
        with self.assertRaises(ValueError):
            engine.Proposal.model_validate(data)
        del data['unexpected']
        data['actions'][0]['shell'] = 'not permitted'
        with self.assertRaises(ValueError):
            engine.Proposal.model_validate(data)

    def test_real_unrepaired_faults_are_rejected(self):
        for kind in PILOTS:
            with self.subTest(kind=kind):
                self.assertEqual(engine.verify(fixture(kind))['passed'], kind == 'healthy')

    def test_address_only_wrong_but_connected_is_rejected(self):
        # Successful pings must not mask an address contract violation.
        data = fixture('ip')
        data['probes'] = fixture('healthy')['probes']
        self.assertFalse(engine.verify(data)['passed'])

    def test_packet_loss_and_latency_requirements(self):
        data = fixture('healthy')
        data['probes']['h1']['ping']['stdout'] = (
            '100 packets transmitted, 99 received, 1% packet loss, time 20000ms\n'
            'rtt min/avg/max/mdev = 1/2/3/1 ms')
        self.assertFalse(engine.verify(data)['passed'])
        self.assertTrue(engine.verify(data, max_loss=1)['passed'])
        data['probes']['h1']['ping']['stdout'] = (
            '100 packets transmitted, 100 received, 0% packet loss, time 20000ms\n'
            'rtt min/avg/max/mdev = 50/90/100/1 ms')
        self.assertFalse(engine.verify(data)['passed'])

    def test_no_guess_when_probe_is_missing(self):
        data = fixture('healthy')
        data['probes'].pop('h2')
        self.assertFalse(engine.verify(data)['passed'])

    def test_too_few_packets(self):
        self.assertFalse(engine.verify(fixture('healthy'), min_packets=101)['passed'])

    def test_safety_vs_semantics_are_different(self):
        p = engine.baseline(fixture('route'))
        p.actions[0].gateway = '10.10.12.3'
        self.assertEqual(engine.safety_errors(p, engine.TOPOLOGY), [])
        self.assertTrue(engine.semantic_errors(p, fixture('route')))

    def test_shell_injection_and_external_devices_rejected(self):
        p = engine.baseline(fixture('route'))
        p.actions[0].gateway = '10.10.12.2; touch /tmp/unwanted'
        self.assertTrue(engine.safety_errors(p, engine.TOPOLOGY))
        p.actions[0].gateway = '10.10.12.2'
        p.actions[0].device = 'host'
        self.assertTrue(engine.safety_errors(p, engine.TOPOLOGY))

    def test_extra_route_rejected_even_when_connectivity_passes(self):
        data = fixture('healthy')
        rewrite(data, 'r1', 'ip -j route show', lambda rows: rows.append(
            {'dst': '10.77.0.0/24', 'gateway': '10.10.12.2', 'dev': 'eth1'}))
        self.assertFalse(engine.verify(data)['passed'])

    def test_prompt_omits_truth_paths_and_metadata(self):
        data = fixture('healthy')
        data['truth'] = 'SECRET_CASE_LABEL'
        data['devices']['r1'][0]['argv'] = ['SECRET_CASE_LABEL']
        data['probes']['h1']['ping']['path'] = 'SECRET_CASE_LABEL'
        self.assertNotIn('SECRET_CASE_LABEL', json.dumps(engine.prompt_payload(data)))

    def test_fingerprints_ignore_counters_but_not_configuration(self):
        data = fixture('healthy')
        record(data, 'r1', 'ip -s link show')['stdout'] = 'different counters'
        self.assertEqual(engine.fingerprint(data), engine.fingerprint(fixture('healthy')))
        self.assertNotEqual(engine.fingerprint(data), engine.fingerprint(fixture('route')))

    def test_invalid_json_fails_closed(self):
        data = fixture('healthy')
        record(data, 'r1', 'ip -j addr show')['stdout'] = 'invalid'
        self.assertFalse(engine.verify(data)['passed'])


class FakeLab:
    """Independent fixed-fixture route lab, only for orchestration tests."""
    def __init__(self):
        self.running = False
        self.state = fixture('healthy')
        self.applied = []

    def restart(self):
        self.running = True
        self.state = fixture('healthy')

    def stop(self):
        self.running = False

    def collect(self, count):
        data = copy.deepcopy(self.state)
        data['collection_seconds'] = 0.1
        return data

    def command(self, device, args):
        if args == ['ip', 'route', 'del', '10.10.2.0/24'] and device == 'r1':
            self.state = fixture('route')
            return {'returncode': 0}
        raise AssertionError((device, args))

    @staticmethod
    def require(record):
        assert record['returncode'] == 0

    def apply(self, proposal):
        self.applied.append(proposal.model_dump())
        good = engine.action('ensure_route', 'r1', 'eth1', '10.10.2.0/24', '10.10.12.2')
        if proposal.actions == [good]:
            self.state = fixture('healthy')
        return {'passed': True, 'issues': [], 'commands': []}


class WorkflowTests(unittest.TestCase):
    def test_sandbox_rejects_noop_and_accepts_correct_repair_without_changing_main(self):
        sandbox = FakeLab()
        main = FakeLab()
        main.state = fixture('route')
        initial = main.collect(20)
        case = next(c for c in runtime.cases() if c['id'] == 'route-r1')
        noop = engine.Proposal(fault_type='healthy', device='none', interface='',
                               evidence=[], explanation='Wrong no-op', actions=[])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            rejected = experiment.validate(noop, initial, sandbox, case, root / 'bad', 20,
                                             {'max_loss': 0, 'max_rtt': 50})
            self.assertFalse(rejected['accepted'])
            accepted = experiment.validate(engine.baseline(initial), initial, sandbox, case,
                                             root / 'good', 20, {'max_loss': 0, 'max_rtt': 50})
            self.assertTrue(accepted['accepted'])
            self.assertEqual(main.state, fixture('route'))
            self.assertFalse(sandbox.running)

    def test_llm_and_validated_share_first_proposal_feedback_only_after_rejection(self):
        initial = fixture('route')
        case = next(c for c in runtime.cases() if c['id'] == 'route-r1')
        noop = engine.Proposal(fault_type='healthy', device='none', interface='', evidence=[],
                               explanation='Wrong no-op', actions=[])
        first = {'passed': True, 'proposal': noop.model_dump(), 'seconds': 1, 'calls': []}
        correction = {'passed': True, 'proposal': engine.baseline(initial).model_dump(), 'seconds': 2, 'calls': []}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            plain = experiment.trial_method('llm', initial, first, FakeLab(), FakeLab(), case, root / 'plain',
                                             20, {'max_loss': 0, 'max_rtt': 50}, 'fake-model', 1, 1)
            with patch('experiment.gemini', return_value=correction) as api:
                validated = experiment.trial_method('validated', initial, first, FakeLab(), FakeLab(), case,
                                                     root / 'validated', 20, {'max_loss': 0, 'max_rtt': 50},
                                                     'fake-model', 1, 1)
            self.assertFalse(plain['requirements_met'])
            self.assertTrue(validated['requirements_met'])
            self.assertEqual(plain['first_proposal'], validated['first_proposal'])
            self.assertEqual(len(validated['validation_attempts']), 2)
            api.assert_called_once()
            self.assertNotIn('case', api.call_args.kwargs['feedback'])

    def test_api_failure_not_silently_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            response = {'passed': False, 'proposal': None, 'seconds': 1, 'calls': [], 'error': '503'}
            case = next(c for c in runtime.cases() if c['id'] == 'route-r1')
            result = experiment.trial_method('llm', fixture('route'), response, FakeLab(), FakeLab(), case,
                                              Path(folder) / 'trial', 20, {'max_loss': 0, 'max_rtt': 50},
                                              'fake-model', 1, 1)
            self.assertEqual(result['status'], 'api_error')
            self.assertTrue((Path(folder) / 'trial' / 'result.json').exists())

    def test_kathara_shell_argument_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            lab = runtime.Lab(Path(folder) / 'lab', Path(folder), Path(folder) / 'commands.jsonl')
            with patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0, 'ok', '')) as run:
                lab.command('r1', ['ip', 'route', 'show'])
            argv = run.call_args.args[0]
            self.assertEqual(argv[-5:], ['r1', '--', '/bin/sh', '-c', 'LC_ALL=C ip route show'])

    def test_main_and_sandbox_have_different_kathara_names(self):
        # Kathara hashes LAB_NAME: distinct folders alone are not sufficient.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            labs = [runtime.Lab(root / name, runtime.ROOT / 'lab-template', root / f'{name}.jsonl')
                    for name in ('main', 'sandbox')]
            for lab in labs:
                with patch.object(lab, 'cli', return_value={'returncode': 0, 'stdout': '', 'stderr': ''}):
                    lab.start()
            names = [(lab.path / 'lab.conf').read_text().splitlines()[0] for lab in labs]
            self.assertNotEqual(names[0], names[1])

    def test_full_runner_writes_three_paired_outcomes(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'run'
            args = argparse.Namespace(out=target, max_loss=0, max_rtt=50, seed=540,
                                      cases=['route-r1'], methods=['rules', 'llm', 'validated'],
                                      repeats=1, count=20, api_attempts=1, repair_retries=0)
            first = {'passed': True, 'proposal': engine.baseline(fixture('route')).model_dump(),
                     'seconds': 1, 'calls': []}
            with patch.dict('os.environ', {'GEMINI_MODEL': 'fake-model', 'GEMINI_API_KEY': 'fake-key'}):
                with patch('experiment.pinned_template', return_value={}), \
                     patch('experiment.Lab', side_effect=lambda *a: FakeLab()), \
                     patch('experiment.gemini', return_value=first) as api:
                    experiment.run(args)
            rows = json.loads((target / 'summary.json').read_text())
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(row['requirements_met'] for row in rows))
            api.assert_called_once()

    def test_summary_skips_shared_api_record_and_retains_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            trial = root / 'trials' / 'route-r1-rep1'
            runtime.save(trial / 'case.json', {'case': runtime.cases()[1], 'replicate': 1})
            runtime.save(trial / 'first-api' / 'result.json', {'passed': False})
            runtime.save(trial / 'llm' / 'result.json', {'method': 'llm', 'status': 'api_error'})
            rows = experiment.write_summary(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['status'], 'api_error')

    def test_unsafe_initial_proposal_can_be_corrected_without_stale_status(self):
        initial = fixture('route')
        case = next(c for c in runtime.cases() if c['id'] == 'route-r1')
        unsafe = engine.baseline(initial)
        unsafe.actions[0].device = 'outside'
        first = {'passed': True, 'proposal': unsafe.model_dump(), 'seconds': 1, 'calls': []}
        corrected = {'passed': True, 'proposal': engine.baseline(initial).model_dump(), 'seconds': 1, 'calls': []}
        with tempfile.TemporaryDirectory() as folder:
            with patch('experiment.gemini', return_value=corrected):
                result = experiment.trial_method('validated', initial, first, FakeLab(), FakeLab(), case,
                                                  Path(folder) / 'trial', 20, {'max_loss': 0, 'max_rtt': 50},
                                                  'fake-model', 1, 1)
            self.assertEqual(result['status'], 'requirements_met')


if __name__ == '__main__':
    unittest.main(verbosity=2)
