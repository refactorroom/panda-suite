"""Verify native campaign evidence against the frozen controls."""
from hashlib import sha256
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from adlc.verification.invaris.loop import controls as g
from adlc.verification.invaris.m5 import require, POLICY


def digest(data):
    return sha256(data).hexdigest()


def check_result(result, key, proof):
    require(result['id'], key, 'result identity')
    require(result['status' if proof else 'verdict'],
            'PROVEN' if proof else 'KILLED', 'nested verdict')


def stages(record, expected):
    require([(s['name'], s['status']) for s in record['stages']],
            [(name, 'OK') for name in expected], 'stages')


def verify(root, report):
    require(report['action'], 'campaign', 'action')
    require(report['campaign'], 'loop', 'campaign')
    stages(report, ['snapshot', 'cleanup'])
    config = (root / 'campaign.json').read_bytes()
    require(report['campaignConfigDigest'], 'sha256:' + digest(config), 'campaign digest')
    require(report['schemaVersion'], 'invaris.evidence/v1alpha4', 'schema')
    require(report['engineVersion'], 'v0.5.0', 'version')
    require(report['decision'], 'ACCEPT', 'decision')
    require(report['acceptancePolicy'], dict(POLICY, minMutationScore=None), 'policy')
    require(report['acceptanceEvaluation']['complete'], True, 'complete')
    require(report['selection'], dict(mode='all', only=[], selected=20, filtered=0), 'selection')
    requirements = report['acceptanceEvaluation']['requirements']
    require(sorted(r['requirement'] for r in requirements), sorted(POLICY), 'requirements')
    for requirement in requirements:
        require(requirement['status'], 'SATISFIED', 'policy result')
        require(requirement['experiments'], [], 'exceptions')
    common = dict(inconclusive=0, mixed=0, notExecuted=0, filtered=0, eligible=10, excluded=0)
    require(report['guardrailSummary'], dict(common, proven=10, unproven=0, proofRate=1), 'proofs')
    require(report['mutationSummary'], dict(common, killed=10, survived=0, invalid=0, score=1), 'kills')
    require([x['id'] for x in report['experiments']],
            [prefix + k for k in g.BAD for prefix in ('proof-', 'kill-')], 'inventory')
    for exp in report['experiments']:
        key = exp['referenceId']
        proof = exp['id'].startswith('proof-')
        label = 'PROVEN' if proof else 'KILLED'
        name = 'check.json' if proof else key + '.json'
        require(exp['id'], ('proof-' if proof else 'kill-') + key, 'reference')
        require(exp['harnessDigest'], 'sha256:' + digest((root / name).read_bytes()), 'harness')
        require(exp['harness'], name, 'harness path')
        require(exp['kind'], 'guardrail' if proof else 'mutation', 'kind')
        require(exp['selection'], 'SELECTED', 'selection')
        require(exp['repeat'], 2, 'repeat')
        require(exp['aggregateVerdict'], label, key)
        require(exp['stability'], 'CONSISTENT', key)
        require(len(exp['attempts']), 2, key)
        for index, attempt in enumerate(exp['attempts'], 1):
            require(attempt['id'], f"{exp['id']}#{index}", 'attempt')
            require(attempt['execution'], 'EXECUTED', 'execution')
            require(attempt['verdict'], label, 'verdict')
            result = attempt['proof' if proof else 'mutation']
            require(result['sourceSnapshot']['sha256'], report['sourceIdentity']['snapshotSha256'], 'snapshot')
            check_result(result, key, proof)
            middle = ['challenged'] if proof else ['validation', 'tests']
            stages(result, ['prepare', 'baseline', 'mutate', *middle, 'cleanup'])
            if proof:
                before = (json.dumps(g.GOOD) + '\n').encode()
                after = (json.dumps(g.defect(key)) + '\n').encode()
                require(result['evidenceStrength'], 'strong', 'strength')
                require(result['baseline']['status'], 'PASS', 'baseline')
                require(result['challenged']['status'], 'FAIL', 'challenge')
                require(result['baseline']['findings'], [], 'clean control')
                for phase, code in [('baseline', 0), ('challenged', 1)]:
                    require(result[phase]['inspected'], 1, 'inspected')
                    require(result[phase]['exitCode'], code, 'exit')
                finding, = result['challenged']['findings']
                require(finding['policyId'], 'adlc-delivery', 'finding policy')
                require(finding['path'], 'trace.json', 'finding path')
                require(finding['ruleId'], key, 'rule')
            else:
                before, after = g.SOURCE.read_bytes(), g.variant(key)
                require(result['mutationId'], 'edit-' + key, 'edit')
                require(result['testIds'], [key], 'tests')
                require(result['validation']['validity'], 'VALID', 'validity')
                require(result['baseline']['tests'], [dict(id=key, status='PASS')], 'baseline')
                require(result['tests']['tests'], [dict(id=key, status='ASSERTION_FAILED')], 'kill')
            require(result['mutation']['beforeSha256'], digest(before), 'preimage')
            require(result['mutation']['afterSha256'], digest(after), 'postimage')


if __name__ == '__main__':
    verify(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_bytes()))
