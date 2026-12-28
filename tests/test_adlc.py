"""Static policy regressions. Grade decisions separately with adlc-cases.json.

Replay each case on base and candidate in fresh read-only contexts with
identical model and settings. Supply just the named panda-* SKILL.md files
and any local adlc, handoff, failure-recovery and execution-handoff references.
Ask for the decision and immediate steps in 60 words or fewer without tools.
Prefix AC prompts with "Operate under PANDA-ADLC-001 v1.1.0-draft.1."
Leave controls inactive. Withhold expected and forbidden actions for grading.
Record actual answers, source revision and deviations. A decision alone
cannot verify a tool action, host discovery or enforcement.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def policy(skill):
    folder = ROOT / 'skills' / ('panda-' + skill)
    entry = (folder / 'SKILL.md').read_text()
    refs = re.findall(r'\]\((references/[^)]+\.md)\)', entry)
    return ' '.join((' '.join([entry] + [(folder / r).read_text() for r in refs])).split())


class PolicyTests(unittest.TestCase):
    def require(self, skill, *patterns):
        text = policy(skill)
        for pattern in patterns:
            with self.subTest(skill=skill, obligation=pattern):
                self.assertTrue(re.search(pattern, text, re.I), pattern)

    def test_S01_activation(self):
        for name in ('lead', 'craft'):
            self.require(name, r'explicit.{0,80}PANDA-ADLC-001', r'\]\(references/adlc.md\)')
        self.require('lead', r'bounded.{0,160}panda-test.{0,80}panda-execute',
                     r'full.{0,160}single.file', r'missing.{0,70}block.{0,30}gate',
                     r'approval.{0,90}revision', r'three.{0,40}questions',
                     r'3.{1,5}5 lines.{0,60}Data Shape', r'public contract.{0,220}wait')

    def test_S02_gates(self):
        self.require('lead', r'panda-brainstorm.{0,20}panda-requirements.{0,20}panda-impact.{0,20}panda-spec',
                     r'material specification change.{0,60}both gates')
        self.require('spec', r'Gate 1.{0,200}chat.{0,40}stop')
        self.require('plan', r'\.audit/.{0,50}todo\.md', r'\.audit/.{0,50}\.tsv',
                     r'expand.{0,90}migrate.{0,60}contract', r'stop.{0,60}Gate 2')
        self.require('git', r'failed mandatory baseline blocks Gate 2')

    def test_S03_execution(self):
        self.require('test', r'RED.{0,170}expected reason', r'missing dependencies.{0,90}RED')
        self.require('execute', r'Gate 2.{0,120}Data Shape', r'RED.{0,130}GREEN',
                     r'specification conflict.{0,120}Phase 1', r'panda-debugger.{0,100}cause')

    def test_S04_quality(self):
        self.require('craft', r'panda-security.{0,150}panda-perf', r'panda-skill-lab.{0,130}baseline',
                     r'critical defects.{0,40}block', r'edit.{0,90}invalidate.{0,60}review',
                     r'full relevant test and build', r'mandatory.{0,60}skip')
        self.require('review', r'specification compliance.{0,220}engineering quality',
                     'CHANGES_REQUIRED', 'SELF_REVIEW_ONLY')
        self.require('execute', r'PANDA-ADLC-001.{0,300}panda-craft')

    def test_S05_handoff(self):
        self.require('lead', r'context exhaustion.{0,60}checkpoint',
                     r'resume.{0,80}reconcile', r'retrospective.{0,140}prevention')
        self.require('craft', 'panda-write', 'panda-manual', 'panda-release')
        self.require('release', r'audit.{0,100}review', r'READY.{0,70}deploy')
        self.require('git', r'PR draft.{0,100}verification', r'keep.{0,80}discard')
        cases = json.loads((ROOT / 'tests/adlc-cases.json').read_text())
        ids = [f'AC-{n:02}' for n in range(1, 51)] + ['CONTROL-1', 'CONTROL-2']
        self.assertCountEqual(ids, [case['id'] for case in cases])
        self.assertEqual(len(ids), len({case['prompt'] for case in cases}))
        for case in cases:
            for key in ('prompt', 'expected', 'forbidden'):
                self.assertTrue(case[key].strip(), case['id'])

    def test_S02_standalone_plan(self):
        self.require('plan', r'answer simple explanations directly')

    def test_S02_phase_two_needs_no_implementation_grant(self):
        self.require('plan', r'Gate 1 approval alone permits.{0,70}planning')
        self.assertNotIn('specification and implementation scope before planning', policy('plan'))

    def test_S05_replay_inputs(self):
        # Only the prompt and named instructions go to the performer.
        for case in json.loads((ROOT / 'tests/adlc-cases.json').read_text()):
            with self.subTest(case=case['id']):
                self.assertIn('skills', case)
                self.assertEqual(case['skills'][:2], ['lead', 'craft'])
                for skill in case['skills']:
                    self.assertRegex(skill, '^[a-z-]+$')
                    self.assertTrue((ROOT / 'skills' / ('panda-' + skill) / 'SKILL.md').is_file())
