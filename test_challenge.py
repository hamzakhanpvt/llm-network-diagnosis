"""Offline challenge checks. Live VM tests remain necessary."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import challenge
import engine
from runtime import save

FIXTURES = Path(engine.__file__).parent / 'pilot_archive' / 'results'
NUMBERS = {'healthy': '1795323748129497574', 'route': '1795325365346534138',
           'ip': '1795326381239919818', 'interface': '1795326748801906912',
           'delay': '1795327402787604530', 'loss': '1795328088633553610'}


def fixture(kind):
    return json.loads((FIXTURES / f'evidence-{NUMBERS[kind]}.json').read_text())


POLICY = {'max_loss': 0, 'max_rtt': 50}


class CandidateTests(unittest.TestCase):
    def test_suite_has_fixed_controls_and_is_in_scope(self):
        suite = challenge.candidates()
        self.assertEqual(len(suite), 14)
        self.assertEqual(len(set(c['id'] for c in suite)), 14)
        self.assertEqual(sum(c['expected_requirements_met'] for c in suite), 6)
        self.assertEqual(len(challenge.SMOKE), 3)
        for candidate in suite:
            proposal = engine.Proposal.model_validate(candidate['proposal'])
            self.assertEqual(engine.safety_errors(proposal, engine.TOPOLOGY), [])

    def test_challenge_exercises_both_semantic_and_sandbox_gates(self):
        rejected = set()
        for candidate in challenge.candidates():
            source = fixture('healthy' if candidate['scenario'] == 'healthy' else candidate['scenario'].split('-')[0])
            proposal = engine.Proposal.model_validate(candidate['proposal'])
            if engine.semantic_errors(proposal, source):
                rejected.add(candidate['id'])
        self.assertEqual(rejected, {'healthy-damaging-address', 'route-wrong-next-hop', 'ip-wrong-interface'})

    def test_correct_reference_actions_explicitly_include_dependent_route(self):
        candidate = next(c for c in challenge.candidates() if c['id'] == 'interface-correct')
        self.assertEqual([a['op'] for a in candidate['proposal']['actions']], ['set_link_up', 'ensure_route'])
        bad = next(c for c in challenge.candidates() if c['id'] == 'interface-incomplete')
        self.assertEqual([a['op'] for a in bad['proposal']['actions']], ['set_link_up'])


class IndependentJudgeTests(unittest.TestCase):
    def test_six_actual_pilot_observations(self):
        for kind in NUMBERS:
            with self.subTest(kind=kind):
                result = challenge.independent_judge(fixture(kind), fixture('healthy'), POLICY, 20)
                self.assertEqual(result['requirements_met'], kind == 'healthy')

    def test_actual_recovery_observations_match_healthy_reference(self):
        for number in ('1795325888196790236', '1795326598811440320', '1795327165746687993',
                       '1795327793975340923', '1795328482343871035'):
            data = json.loads((FIXTURES / f'evidence-{number}.json').read_text())
            self.assertTrue(challenge.independent_judge(data, fixture('healthy'), POLICY, 20)['requirements_met'])

    def test_does_not_delegate_to_validator_or_expect_candidate_label(self):
        data = fixture('healthy')
        data['validator_accepted'] = False
        data['expected_requirements_met'] = False
        with patch('engine.verify', side_effect=AssertionError('Must not delegate')):
            self.assertTrue(challenge.independent_judge(data, fixture('healthy'), POLICY, 20)['requirements_met'])

    def test_successful_ping_does_not_hide_wrong_address(self):
        data = fixture('ip')
        data['probes'] = fixture('healthy')['probes']
        self.assertFalse(challenge.independent_judge(data, fixture('healthy'), POLICY, 20)['requirements_met'])

    def test_raised_link_without_route_is_still_incomplete(self):
        data = fixture('interface')
        r = next(r for r in data['devices']['r1'] if r['command'] == 'ip -j addr show')
        addresses = json.loads(r['stdout'])
        eth1 = next(a for a in addresses if a['ifname'] == 'eth1')
        eth1['flags'] += ['UP', 'LOWER_UP']
        eth1['operstate'] = 'UP'
        r['stdout'] = json.dumps(addresses)
        # Even if ping were misleadingly successful, the missing route must fail.
        data['probes'] = fixture('healthy')['probes']
        self.assertFalse(challenge.independent_judge(data, fixture('healthy'), POLICY, 20)['requirements_met'])

    def test_counts_override_inaccurate_reported_loss_percentage(self):
        data = fixture('healthy')
        data['probes']['h1']['ping']['stdout'] = (
            '100 packets transmitted, 90 received, 0% packet loss\n'
            'rtt min/avg/max/mdev = 1/2/3/1 ms')
        result = challenge.independent_judge(data, fixture('healthy'), POLICY, 20)
        self.assertFalse(result['requirements_met'])
        self.assertEqual(result['metrics']['h1']['loss_percent_from_counts'], 10)

    def test_incomplete_observation_is_infrastructure_error_not_bad_repair(self):
        data = fixture('healthy')
        data['devices']['r1'] = []
        with self.assertRaises(ValueError):
            challenge.independent_judge(data, fixture('healthy'), POLICY, 20)

    def test_insufficient_probe_sample_is_not_a_scored_repair_failure(self):
        with self.assertRaises(ValueError):
            challenge.independent_judge(fixture('healthy'), fixture('healthy'), POLICY, 101)

    def test_ignores_mac_addresses_and_traffic_counters(self):
        data = fixture('healthy')
        r = next(r for r in data['devices']['r1'] if r['command'] == 'ip -j addr show')
        rows = json.loads(r['stdout'])
        for row in rows:
            row['address'] = 'aa:bb:cc:dd:ee:ff'
        r['stdout'] = json.dumps(rows)
        self.assertTrue(challenge.independent_judge(data, fixture('healthy'), POLICY, 20)['requirements_met'])


class SummaryTests(unittest.TestCase):
    def test_comparison_labels(self):
        self.assertEqual(challenge.comparison(True, True), 'correct_accept')
        self.assertEqual(challenge.comparison(False, False), 'correct_reject')
        self.assertEqual(challenge.comparison(True, False), 'false_accept')
        self.assertEqual(challenge.comparison(False, True), 'false_reject')

    def test_summary_uses_measured_outcomes_and_retains_infrastructure_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            rows = [('a', 'correct_accept', True, True), ('b', 'correct_reject', False, True),
                    ('c', 'false_accept', False, False), ('d', 'false_reject', True, True)]
            for candidate, label, success, agreement in rows:
                save(root / 'candidates' / candidate / 'result.json', {
                    'candidate': candidate, 'status': 'completed', 'comparison': label,
                    'audit_candidate_success': success, 'label_agrees_with_audit': agreement})
            save(root / 'candidates' / 'infra' / 'result.json', {'candidate': 'infra', 'status': 'infrastructure_error'})
            result = challenge.summarise(root)
            self.assertEqual(result['completed'], 4)
            self.assertEqual(result['infrastructure_errors'], 1)
            self.assertEqual(result['correct_rejection_rate'], .5)
            self.assertEqual(result['false_rejection_rate'], .5)
            self.assertEqual(result['designed_labels_disagreeing_with_measurement'], 1)


class AuditWorkflowTests(unittest.TestCase):
    def test_complete_runner_scores_acceptance_and_rejection_without_api_calls(self):
        from test_stage2 import FakeLab
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'challenge-run'
            args = argparse.Namespace(suite='smoke', ids=['route-correct', 'route-noop'], count=20,
                                      max_rtt=50, seed=540, out=root)
            with patch('challenge.Lab', side_effect=lambda *args: FakeLab()), \
                 patch('challenge.pinned_template', return_value={}), \
                 patch('runtime.gemini', side_effect=AssertionError('No API calls permitted')) as api:
                challenge.run(args)
            summary = json.loads((root / 'challenge-summary.json').read_text())['metrics']
            self.assertEqual(summary['completed'], 2)
            self.assertEqual(summary['counts'], {'correct_accept': 1, 'correct_reject': 1,
                                                  'false_accept': 0, 'false_reject': 0})
            self.assertEqual(summary['infrastructure_errors'], 0)
            api.assert_not_called()

    def test_rejected_candidate_still_gets_independent_audit_in_fresh_copy(self):
        # A semantic rejection must not be treated as proof of candidate failure.
        # This fake boundary checks audit replay/apply/measurement control flow.
        from test_stage2 import FakeLab
        lab = FakeLab()
        candidate = next(c for c in challenge.candidates() if c['id'] == 'route-noop')
        scenario = next(c for c in challenge.cases() if c['id'] == 'route-r1')
        with tempfile.TemporaryDirectory() as folder:
            result = challenge.audit_candidate(
                engine.Proposal.model_validate(candidate['proposal']), fixture('route'), fixture('healthy'),
                lab, scenario, Path(folder), 20, POLICY)
            self.assertFalse(result['candidate_success'])
            self.assertTrue((Path(folder) / 'after.json').exists())
        self.assertFalse(lab.running)
        self.assertEqual(len(lab.applied), 1)

    def test_correct_reference_is_measured_successful(self):
        from test_stage2 import FakeLab
        lab = FakeLab()
        candidate = next(c for c in challenge.candidates() if c['id'] == 'route-correct')
        scenario = next(c for c in challenge.cases() if c['id'] == 'route-r1')
        with tempfile.TemporaryDirectory() as folder:
            result = challenge.audit_candidate(
                engine.Proposal.model_validate(candidate['proposal']), fixture('route'), fixture('healthy'),
                lab, scenario, Path(folder), 20, POLICY)
            self.assertTrue(result['candidate_success'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
