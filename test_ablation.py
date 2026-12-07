"""Offline tests for the 'checked' ablation method: quick check + rule-based differences, no sandbox."""
import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import engine
import experiment
import runtime
from test_stage2 import FakeLab, fixture

ROUTE_R1 = dict(value='10.10.2.0/24', gateway='10.10.12.2')


def proposal(*actions):
    return engine.Proposal(fault_type='interface', device='r1', interface='eth1', evidence=[],
                           explanation='', actions=list(actions))


class StaticCheckTests(unittest.TestCase):
    def test_incomplete_link_repair_reports_missing_route(self):
        report = experiment.static_check(proposal(engine.action('set_link_up', 'r1', 'eth1')), fixture('interface'))
        self.assertFalse(report['accepted'])
        self.assertFalse(report['sandbox_tested'])
        self.assertEqual(report['issues'], ['r1: missing intended route 10.10.2.0/24 via 10.10.12.2 dev eth1'])

    def test_complete_link_repair_is_accepted(self):
        p = proposal(engine.action('set_link_up', 'r1', 'eth1'),
                     engine.action('ensure_route', 'r1', 'eth1', ROUTE_R1['value'], ROUTE_R1['gateway']))
        self.assertTrue(experiment.static_check(p, fixture('interface'))['accepted'])

    def test_wrong_interface_route_is_stopped_by_quick_check(self):
        p = proposal(engine.action('set_link_up', 'r1', 'eth1'),
                     engine.action('ensure_route', 'r1', 'eth0', ROUTE_R1['value'], ROUTE_R1['gateway']))
        report = experiment.static_check(p, fixture('interface'))
        self.assertFalse(report['accepted'])
        self.assertTrue(report['semantic_issues'])

    def test_remaining_netem_is_reported(self):
        report = experiment.static_check(proposal(), fixture('delay'))
        self.assertFalse(report['accepted'])
        self.assertTrue(any('delay or loss setting remains' in i for i in report['issues']))

    def test_healthy_no_change_is_accepted(self):
        report = experiment.static_check(proposal(), fixture('healthy'))
        self.assertTrue(report['accepted'])
        self.assertEqual(report['issues'], [])


class CheckedWorkflowTests(unittest.TestCase):
    def test_checked_retries_with_feedback_and_never_uses_sandbox(self):
        initial = fixture('route')
        case = next(c for c in runtime.cases() if c['id'] == 'route-r1')
        noop = engine.Proposal(fault_type='healthy', device='none', interface='', evidence=[],
                               explanation='Wrong no-op', actions=[])
        first = {'passed': True, 'proposal': noop.model_dump(), 'seconds': 1, 'calls': []}
        correction = {'passed': True, 'proposal': engine.baseline(initial).model_dump(), 'seconds': 2, 'calls': []}
        sandbox = FakeLab()
        with tempfile.TemporaryDirectory() as folder:
            with patch('experiment.gemini', return_value=correction) as api:
                result = experiment.trial_method('checked', initial, first, FakeLab(), sandbox, case,
                                                 Path(folder) / 'checked', 20, {'max_loss': 0, 'max_rtt': 50},
                                                 'fake-model', 1, 1)
            self.assertTrue(result['requirements_met'])
            self.assertEqual(len(result['validation_attempts']), 2)
            self.assertFalse(any(a['sandbox_tested'] for a in result['validation_attempts']))
            self.assertIn('missing intended route', api.call_args.kwargs['feedback']['issues'][0])
            self.assertFalse(sandbox.running)
            self.assertEqual(sandbox.applied, [])

    def test_full_runner_writes_four_paired_outcomes(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'run'
            args = argparse.Namespace(out=target, max_loss=0, max_rtt=50, seed=542, cases=['route-r1'],
                                      methods=['rules', 'llm', 'validated', 'checked'], repeats=1, count=20,
                                      api_attempts=1, repair_retries=1)
            first = {'passed': True, 'proposal': engine.baseline(fixture('route')).model_dump(),
                     'seconds': 1, 'calls': []}
            with patch.dict('os.environ', {'GEMINI_MODEL': 'fake-model', 'GEMINI_API_KEY': 'fake-key'}):
                with patch('experiment.pinned_template', return_value={}), \
                     patch('experiment.Lab', side_effect=lambda *a: FakeLab()), \
                     patch('experiment.gemini', return_value=first) as api:
                    experiment.run(args)
            rows = json.loads((target / 'summary.json').read_text())
            self.assertEqual(sorted(r['method'] for r in rows), ['checked', 'llm', 'rules', 'validated'])
            self.assertTrue(all(r['requirements_met'] for r in rows))
            api.assert_called_once()


if __name__ == '__main__':
    unittest.main()
