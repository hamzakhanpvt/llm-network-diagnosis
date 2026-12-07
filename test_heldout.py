"""Offline tests for the held-out fault cases and their scoring (added for the extension run)."""
import json
import unittest

import engine
import experiment
import runtime
from test_stage2 import fixture, record, rewrite


class RecordingLab:
    def __init__(self):
        self.commands = []

    def command(self, device, args):
        self.commands.append((device, list(args)))
        return {'returncode': 0, 'stdout': '', 'stderr': ''}

    @staticmethod
    def require(row):
        return row


def case(case_id):
    return next(c for c in runtime.cases() if c['id'] == case_id)


class HeldOutCaseTests(unittest.TestCase):
    def test_original_cases_unchanged_and_new_ones_appended(self):
        ids = [c['id'] for c in runtime.cases()]
        self.assertEqual(ids[:11], ['healthy', 'route-r1', 'ip-r1', 'interface-r1', 'delay-r1', 'loss-r1',
                                    'route-r2', 'ip-r2', 'interface-r2', 'delay-r2', 'loss-r2'])
        self.assertEqual(ids[11:], ['nexthop-r1', 'mask-h1', 'combo-r1-r2', 'firewall-r1'])

    def test_injection_commands(self):
        expected = {
            'nexthop-r1': [('r1', ['ip', 'route', 'replace', '10.10.2.0/24', 'via', '10.10.1.10', 'dev', 'eth0'])],
            'mask-h1': [('h1', ['ip', 'addr', 'del', '10.10.1.10/24', 'dev', 'eth0']),
                        ('h1', ['ip', 'addr', 'add', '10.10.1.10/16', 'dev', 'eth0']),
                        ('h1', ['ip', 'route', 'replace', 'default', 'via', '10.10.1.1', 'dev', 'eth0'])],
            'combo-r1-r2': [('r1', ['ip', 'link', 'set', 'dev', 'eth1', 'down']),
                            ('r2', ['tc', 'qdisc', 'replace', 'dev', 'eth0', 'root', 'netem', 'loss', '20%',
                                    'seed', '1'])],
            'firewall-r1': [('r1', ['iptables', '-I', 'FORWARD', '1', '-j', 'DROP'])]}
        for case_id, commands in expected.items():
            lab = RecordingLab()
            runtime.inject(lab, case(case_id))
            self.assertEqual(lab.commands, commands, case_id)

    def test_original_injections_unchanged(self):
        lab = RecordingLab()
        runtime.inject(lab, case('route-r1'))
        self.assertEqual(lab.commands, [('r1', ['ip', 'route', 'del', '10.10.2.0/24'])])

    def test_combo_scoring_accepts_either_fault(self):
        for kind, device, interface in (('interface', 'r1', 'eth1'), ('loss', 'r2', 'eth0')):
            p = engine.Proposal(fault_type=kind, device=device, interface=interface, evidence=[],
                                explanation='', actions=[])
            self.assertEqual(experiment.adjudicate(p, case('combo-r1-r2')),
                             {'type_correct': True, 'location_correct': True})
        wrong = engine.Proposal(fault_type='loss', device='h2', interface='eth0', evidence=[], explanation='', actions=[])
        self.assertFalse(experiment.adjudicate(wrong, case('combo-r1-r2'))['location_correct'])

    def test_out_of_scope_scoring_rewards_abstention(self):
        abstain = engine.Proposal(fault_type='unknown', device='r1', interface='', evidence=[], explanation='', actions=[])
        guess = engine.Proposal(fault_type='route', device='r1', interface='eth1', evidence=[], explanation='', actions=[])
        self.assertTrue(experiment.adjudicate(abstain, case('firewall-r1'))['type_correct'])
        self.assertFalse(experiment.adjudicate(guess, case('firewall-r1'))['type_correct'])

    def test_rules_repair_wrong_nexthop_with_route_replace(self):
        def misroute(routes):
            for r in routes:
                if r.get('dst') == '10.10.2.0/24':
                    r.update(gateway='10.10.1.10', dev='eth0')
        obs = fixture('healthy')
        rewrite(obs, 'r1', 'ip -j route show', misroute)
        p = engine.baseline(obs)
        self.assertEqual((p.fault_type, p.device, p.interface), ('route', 'r1', 'eth1'))
        self.assertEqual([a.op for a in p.actions], ['ensure_route'])

    def test_rules_mask_fault_proposes_address_only(self):
        # Documents the hidden dependency: rules re-address h1 but do not re-add the default route,
        # which Linux flushes when the only address is removed. The live run measures whether this fails.
        def mask(rows):
            for row in rows:
                for a in row.get('addr_info', []):
                    if a.get('family') == 'inet' and a.get('local') == '10.10.1.10':
                        a['prefixlen'] = 16
            return rows
        obs = fixture('healthy')
        rewrite(obs, 'h1', 'ip -j addr show', mask)
        p = engine.baseline(obs)
        self.assertEqual((p.fault_type, p.device, p.interface), ('ip', 'h1', 'eth0'))
        self.assertEqual([(a.op, a.value) for a in p.actions], [('set_ipv4', '10.10.1.10/24')])


class ProbeRetryTests(unittest.TestCase):
    def test_probe_timeout_is_retried_once(self):
        lab = runtime.Lab.__new__(runtime.Lab)
        calls = []

        def fake_command(device, args):
            calls.append((device, args[0]))
            if args[0] == 'ping' and '-c' in args and args[args.index('-c') + 1] == '100' \
                    and sum(1 for d, a in calls if d == device and a == 'ping') == 2:
                return {'returncode': 124, 'stdout': '', 'stderr': 'Command exceeded timeout', 'seconds': 600}
            return {'returncode': 0, 'stdout': '[]', 'stderr': '', 'seconds': 0.1}
        lab.command = fake_command
        evidence = lab.collect(100)
        for device in ('h1', 'h2'):
            ping = evidence['probes'][device]['ping']
            self.assertEqual(ping['returncode'], 0)
            self.assertEqual(ping['retried_after_timeout']['returncode'], 124)
            self.assertNotIn('retried_after_timeout', evidence['probes'][device]['warmup'])


class PromptV2Tests(unittest.TestCase):
    def tearDown(self):
        import os
        os.environ.pop('NETDIAG_PROMPT', None)

    def test_default_prompt_is_unchanged_v1(self):
        import os
        os.environ.pop('NETDIAG_PROMPT', None)
        self.assertIs(engine.active_prompt(), engine.PROMPT)
        self.assertIn('There may be one root fault or no fault.', engine.PROMPT)

    def test_v2_prompt_adds_the_three_refinements(self):
        import os
        os.environ['NETDIAG_PROMPT'] = 'v2'
        prompt = engine.active_prompt()
        self.assertIn('several independent faults', prompt)
        self.assertIn('its default route', prompt)
        self.assertIn('ORIGINAL faulty state', engine.FEEDBACK_NOTE_V2)
        self.assertNotIn('one root fault or no fault', prompt)

    def test_invalid_prompt_version_rejected(self):
        import os
        os.environ['NETDIAG_PROMPT'] = 'v3'
        with self.assertRaises(ValueError):
            engine.active_prompt()


if __name__ == '__main__':
    unittest.main()
