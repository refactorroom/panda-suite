"""Hermetic normalized exports. Native build acceptance also needs both real archives."""
import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from scripts import check_release_evidence as evidence
from scripts.catalog import ROOT
from validator import lanes


def encode(value):
    return json.dumps(value, sort_keys=True).encode()


def pin(name, raw):
    return dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def example(push=False, native=False, method='merge'):
    repo = dict(name='example/suite', id=10)
    base, head, tested, actual, tree = [c * 40 for c in 'abcde']
    pr = dict(number=12, target='main', source='dev', base_repo=repo.copy(), head_repo=repo.copy(),
              base=base, head=head, tested=tested, tested_parents=[base, head], merge_base=base,
              tree=tree, role='content', paths=12, manifest_sha256='1' * 64,
              base_inventory='2' * 64, destination='3' * 64,
              base_policy_sha256='4' * 64, tested_policy_sha256='4' * 64, policy_approved=True,
              author_id=11, approvals=[dict(reviewer_id=12, head=head)], threads_resolved=True)
    if push and not native:
        pr.update(role='policy', paths=1, destination=pr['base_inventory'],
                  policy_path='tests/baselines/exceptions.json', tested_policy_sha256='5' * 64)
    if push:
        pr['result'] = dict(method=method, sha=actual, tree=tree,
                            parents=[base] if method == 'squash' else [base, head],
                            next_base_with_head=[base if method == 'squash' else head])
    ref = 'refs/heads/main' if push else 'refs/pull/12/merge'
    workflow = repo['name'] + '/.github/workflows/tests.yml@' + ref
    sha = actual if push else tested
    jobs = ['python', 'node', 'consumer']
    if native:
        jobs.extend(['validator-darwin-arm64', 'validator-linux-x64', 'validator-parity'])
    checks = [dict(name=name, producer_id=25, sha=sha, conclusion='success', workflow=workflow,
                   run_id=62, attempt=2, environment='github-hosted') for name in jobs]
    data = dict(schema_version=1, repository=repo, event='push' if push else 'pull_request',
                subject=sha, checks=checks, rules_sha256='6' * 64)
    if native:
        data['validators'] = dict(source=dict(commit=sha, repository=repo['name'], run='62', attempt='2',
                                              workflow=workflow, environment='github-hosted'),
                                  base_sha256=lanes.BASE_DIGEST)
    if push:
        data['push'] = dict(ref=ref, before=base, after=actual, protected=True, promotion=pr)
    else:
        data['pull_request'] = pr
    return data


class Export(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.home / 'artifacts'
        self.root.mkdir(mode=0o700)
        self.raw = self.root / 'observation.json'
        self.expected = self.home / 'policy.json'
        self.receipts = self.home / 'records.json'
        self.args = ['--expected', str(self.expected), '--receipts', str(self.receipts), '--root', str(self.root)]

    def prepare(self, expected, observed=None):
        # Even a freshly rehashed export must satisfy the independently supplied facts.
        if observed is None:
            observed = expected
        raw = encode(observed)
        self.raw.write_bytes(raw)
        files = [pin(self.raw.name, raw)]
        self.expected.write_bytes(encode(dict(expected, pins=files)))
        self.receipts.write_bytes(encode(dict(observed, manifest=files)))

    def check(self, code, reason=None, cli=False):
        if cli:
            run = subprocess.run([sys.executable, str(ROOT / 'scripts/check_release_evidence.py'), *self.args],
                                 cwd=self.home, capture_output=True, text=True, timeout=15)
            self.assertEqual(run.stderr, '')
            result, output = run.returncode, run.stdout
        else:
            out = io.StringIO()
            with redirect_stdout(out):
                result = evidence.main(self.args)
            output = out.getvalue()
        self.assertEqual(result, code, output)
        self.assertEqual(len(output.splitlines()), 1)
        self.assertNotIn('PRIVATE', output)
        report = json.loads(output)
        self.assertEqual(set(report), {'status', 'subject', 'reasons', 'schema_version',
                                       'authority_verified', 'release_decision'})
        self.assertIs(report['authority_verified'], False)
        self.assertEqual(report['release_decision'], 'HOLD')
        self.assertEqual(report['schema_version'], 1)
        self.assertEqual(report['status'], ['consistent', 'hold', 'invalid'][code])
        self.assertEqual(bool(report['reasons']), bool(code))
        if reason:
            self.assertEqual(report['reasons'], [reason])

    def test_cli_pr_and_policy_push(self):
        for push in (False, True):
            self.prepare(example(push))
            self.check(0, cli=True)
        self.raw.write_bytes(b'PRIVATE')
        self.check(1, 'file_binding', cli=True)
        self.receipts.write_bytes(b'{"PRIVATE":1,"PRIVATE":2}')
        self.check(2, cli=True)

    def test_strict_shapes_and_redaction(self):
        for key, value in [('schema_version', True), ('schema_version', 1.0), ('checks', []),
                           ('subject', '7'*39), ('repository', None), ('rules_sha256', 'x'*64),
                           ('push', {}), ('command', 'PRIVATE')]:
            with self.subTest(key=key, value=value):
                self.prepare(dict(example(), **{key: value}))
                self.check(2)
        for key, value in [('number', True), ('paths', False), ('author_id', 0),
                           ('source', ' '), ('tested_parents', []), ('head', 'F'*40)]:
            data = example()
            data['pull_request'][key] = value
            self.prepare(data)
            self.check(2)
        for file in (self.expected, self.receipts):
            self.prepare(example())
            file.write_bytes(file.read_bytes().replace(b'"producer_id": 25', b'"producer_id": 25,"producer_id": 25'))
            self.check(2)
            self.prepare(example())
            data = json.loads(file.read_bytes())
            del data['pull_request']['head_repo']
            file.write_bytes(encode(data))
            self.check(2)

    def test_paths_aliases_and_bounds(self):
        for path in ('../x', '/tmp/file', './observation.json', 'a//b', 'OBSERVATION.json', 'a\\b'):
            self.prepare(example())
            data = json.loads(self.receipts.read_bytes())
            data['manifest'][0]['path'] = path
            self.receipts.write_bytes(encode(data))
            self.check(2)
        self.prepare(example())
        self.raw.unlink()
        self.check(1)
        self.raw.symlink_to(self.receipts)
        self.check(2)
        self.raw.unlink()
        self.raw.hardlink_to(self.receipts)
        self.check(2)
        self.raw.unlink()
        self.raw.write_bytes(b'z' * (1024 * 1024 + 1))
        self.check(2)
        self.prepare(example())
        (self.home / 'alias').symlink_to(self.root, target_is_directory=True)
        self.args[-1] = str(self.home / 'alias')
        self.check(2)
        self.args[-1] = str(self.root)
        self.args[3] = str(self.expected)
        self.check(2)

    def test_recomputed_original_cannot_contradict_receipt(self):
        data = example()
        self.prepare(data)
        data['checks'][0]['conclusion'] = 'failure'
        self.receipts.write_bytes(encode(dict(data, manifest=[pin(self.raw.name, self.raw.read_bytes())])))
        self.check(1, 'original_export')
        self.prepare(data)
        policy = json.loads(self.expected.read_bytes())
        policy['pins'][0]['bytes'] = True
        self.expected.write_bytes(encode(policy))
        self.check(2)

    def test_manifest_coverage_and_private_root(self):
        self.prepare(example())
        data = json.loads(self.receipts.read_bytes())
        data['manifest'] *= 2
        self.receipts.write_bytes(encode(data))
        self.check(2)
        self.prepare(example())
        self.root.chmod(0o755)
        self.check(2)
        self.root.chmod(0o700)
        self.check(0)

    def test_pr_identity_policy_and_review(self):
        expected = example()
        for key, value in [('target', 'Main'), ('source', 'Dev'), ('number', 13),
                           ('base_repo', dict(id=99, name='example/suite')),
                           ('head_repo', dict(id=10, name='Example/suite')), ('base', '9'*40),
                           ('head', '7'*40), ('tested', '7'*40), ('tree', '6'*40),
                           ('tested_parents', ['b'*40, 'a'*40]), ('merge_base', 'b'*40),
                           ('policy_approved', False), ('tested_policy_sha256', '8'*64),
                           ('approvals', [dict(reviewer_id=11, head='b'*40)]), ('threads_resolved', False)]:
            with self.subTest(key=key):
                observed = copy.deepcopy(expected)
                observed['pull_request'][key] = value
                self.prepare(expected, observed)
                self.check(1)
        for key in ('rules_sha256', 'subject'):
            self.prepare(expected, dict(expected, **{key: '9' * len(expected[key])}))
            self.check(1)

    def test_required_jobs_and_attempts(self):
        expected = example()
        for key, value in [('producer_id', 1), ('sha', 'a'*40), ('name', 'Python'),
                           ('run_id', 61), ('attempt', 1), ('environment', 'self-hosted'),
                           ('workflow', 'example/suite/.github/workflows/tests.yml@refs/heads/main')]:
            observed = copy.deepcopy(expected)
            observed['checks'][0][key] = value
            self.prepare(expected, observed)
            self.check(1)
        for status in ('skipped', 'cancelled', 'failure', 'pending'):
            self.prepare(expected, dict(expected, checks=[dict(c, conclusion=status) for c in expected['checks']]))
            self.check(1)
        for checks in (expected['checks'][:2], expected['checks'] + expected['checks'][:1]):
            self.prepare(expected, dict(expected, checks=checks))
            self.check(1)

    def test_feature_transition_and_recovery(self):
        doc = example()
        pr = doc['pull_request']
        pr.update(target='dev', source='feature/restore', role='recovery')
        self.prepare(doc)
        self.check(0)
        shifted = copy.deepcopy(doc)
        shifted['pull_request']['base_policy_sha256'] = '8'*64
        self.prepare(doc, shifted)
        self.check(1)
        pr.update(tested_policy_sha256='9'*64, role='transition')
        self.prepare(doc)
        self.check(0)
        pr.update(source='main')
        self.prepare(doc)
        self.check(1)

    def test_merge_squash_and_ancestry(self):
        for method in ('merge', 'squash'):
            data = example(push=True, method=method)
            self.prepare(data)
            self.check(0)
            for key, value in [('before', '7'*40), ('after', 'c'*40), ('protected', False), ('ref', 'refs/heads/Main')]:
                broken = copy.deepcopy(data)
                broken['push'][key] = value
                self.prepare(broken)
                self.check(1)
            for key, value in [('next_base_with_head', ['7'*40]), ('parents', ['c'*40]),
                               ('tree', '8'*40), ('sha', 'c'*40)]:
                broken = copy.deepcopy(data)
                broken['push']['promotion']['result'][key] = value
                self.prepare(broken)
                self.check(1)
            for key, value in [('paths', 2), ('policy_path', 'scripts/other.py'), ('destination', '3'*64)]:
                broken = copy.deepcopy(data)
                broken['push']['promotion'][key] = value
                self.prepare(broken)
                self.check(1)
            del data['push']['promotion']['result']
            self.prepare(data)
            self.check(1, 'protected_result')

    def test_final_push_needs_both_legs_parity_and_pinned_consumer(self):
        doc = example(push=True, native=True)
        for key, value in [('run_id', 9), ('attempt', 1), ('environment', 'self-hosted'),
                           ('workflow', 'example/suite/.github/workflows/docs.yml@refs/heads/main')]:
            for job in (-1, -2, -3):
                broken = copy.deepcopy(doc)
                broken['checks'][job][key] = value
                with self.assertRaises(evidence.Hold):
                    evidence.check_jobs(broken, 'refs/heads/main')
        for job in (-1, -2, -3):
            broken = copy.deepcopy(doc)
            del broken['checks'][job]
            with self.assertRaisesRegex(evidence.Hold, 'missing_validator_job'):
                evidence.check_jobs(broken, 'refs/heads/main')
        broken = copy.deepcopy(doc)
        broken['validators']['base_sha256'] = '0' * 64
        with self.assertRaisesRegex(evidence.Hold, 'validator_source'):
            evidence.check_jobs(broken, 'refs/heads/main')
        self.prepare(doc)
        self.check(1, 'missing_or_extra_artifact')
        del doc['validators']
        self.prepare(doc)
        self.check(2)

    def test_native_readers_receive_the_snapshot_and_independent_source(self):
        data = example(push=True, native=True)
        source = data['validators']['source']
        documents = []
        for target in ('darwin-arm64', 'linux-x64'):
            receipt = dict(target=target, archive=f'validator-{evidence.build.version()}-{target}.tar', source=source)
            documents.append((receipt, dict(target=target)))
        with patch.object(evidence, 'native_documents', side_effect=documents), \
                patch.object(evidence, 'bounded_tar') as bound, \
                patch.object(lanes, 'run') as runs, \
                patch.object(evidence.build, 'verify_pair') as pair, \
                patch.object(evidence.build, 'identity', side_effect=AssertionError):
            evidence.compare(data, copy.deepcopy(data), self.root)
        self.assertEqual([call.args for call in runs.call_args_list], [
            ('check', t, self.root / ('validator-' + t)) for t in ('darwin-arm64', 'linux-x64')])
        self.assertEqual(bound.call_count, 2)
        pair.assert_called_once_with(self.root, source)
        documents[0][0]['source'] = {'local': True}
        with patch.object(evidence, 'native_documents', return_value=documents[0]), \
                self.assertRaisesRegex(evidence.Hold, 'native_source'):
            evidence.compare(data, data, self.root)

    def test_native_receipt_types_and_duplicates(self):
        (self.root / 'receipt.json').write_text('{"target":"a","target":"b"}')
        with self.assertRaises(ValueError):
            evidence.native_documents(self.root)
        receipt = dict(target='linux-x64', source={'local': True}, builder='1'*64, inputs={'unit': '2'*64},
                       archive='test.tar', sha256='3'*64, bytes=1, dependency_digest='4'*64,
                       redistribution='pending independent review', tests=2, packed='5'*64, absent='6'*64,
                       licences={k: '7'*64 for k in ('LICENSE', 'NOTICES.txt', 'lib/python3.12/LICENSE.txt')},
                       manifest=dict(version='2.4.0', platform='linux-x64', python='3.12.16',
                                     dependencies={'thing': '1'}, readers={'reader': '8'*64}))
        (self.root / 'receipt.json').write_bytes(encode(receipt))
        lane = dict(target='linux-x64', tests=3, sha256={
            k: '1'*64 for k in ('receipt.json', 'node-only.tap', 'bundled.tap')})
        path = self.root / 'lanes.json'
        path.write_bytes(encode(lane))
        self.assertEqual(evidence.native_documents(self.root), (receipt, lane))
        for bad in (encode(dict(lane, tests=True)), encode(dict(lane, tests=3.0)),
                    encode(lane).replace(b'"tests": 3', b'"tests": 3, "tests": 3')):
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                evidence.native_documents(self.root)

    def test_native_receipt_cannot_stand_in_for_parity(self):
        data = example(push=True, native=True)
        with patch.object(evidence, 'native_documents', return_value=(
                dict(target='darwin-arm64', source=data['validators']['source'],
                     archive=f'validator-{evidence.build.version()}-darwin-arm64.tar'),
                dict(target='darwin-arm64'))), patch.object(lanes, 'run', side_effect=ValueError), \
                patch.object(evidence.build, 'verify_pair') as pair, self.assertRaisesRegex(evidence.Hold, 'ordered_lanes'):
            evidence.compare(data, copy.deepcopy(data), self.root)
        pair.assert_not_called()

    def test_uncompressed_tar_boundary(self):
        archive = self.root / 'proof.tar'
        for name, mode, kind in [('safe', 'w', tarfile.REGTYPE), ('../bad', 'w', tarfile.REGTYPE),
                                 ('alias', 'w', tarfile.SYMTYPE), ('compressed', 'w:gz', tarfile.REGTYPE)]:
            with tarfile.open(archive, mode) as stream:
                entry = tarfile.TarInfo(name)
                entry.type = kind
                stream.addfile(entry)
            if name == 'safe':
                evidence.bounded_tar(archive)
            else:
                with self.assertRaises((ValueError, tarfile.TarError)):
                    evidence.bounded_tar(archive)


class TargetReport(unittest.TestCase):
    def setUp(self):
        self.version = '2.4.0'
        self.target = 'linux-x64'
        self.source = example(push=True, native=True)['validators']['source']
        self.receipt = dict(source=self.source, target=self.target,
                            sha256='a'*64, licences={'LICENSE': 'e'*64},
                            manifest=dict(python='3.12.16'), archive='validator-2.4.0-linux-x64.tar')
        self.subject = dict(target=self.target, source=self.source['commit'], package='b'*64,
                            record='c'*64, reader='d'*64, archive='a'*64, native_receipt_sha256='1'*64)
        self.proof = dict(**self.subject, os='linux', arch='x86_64', tap='verified transcript')
        self.observation = dict(final=self.proof, prior_failures=['first-run'],
                                review=dict(**self.subject, reviewer='owner', approved=True,
                                            licences=self.receipt['licences'], provenance=True,
                                            date='2026-12-26', reference='review-1'))

    def row(self):
        with patch.object(evidence.build, 'final_checks') as check:
            result = evidence.target_report(self.version, self.subject, self.receipt, self.observation)
            if result['technical'] == 'pass':
                check.assert_called_once_with('verified transcript', self.target, 'b'*64)
            return result

    def test_pass_and_approval_without_publication(self):
        row = self.row()
        self.assertEqual(row['technical'], 'pass')
        self.assertTrue(row['approved'])
        self.assertEqual(row['prior_failures'], ['first-run'])
        self.assertFalse(row['download_verified'])
        download = dict(archive=self.receipt['archive'], release_tag='v2.4.0', sha256='a'*64)
        self.observation['download'] = download
        self.assertTrue(self.row()['download_verified'])
        for field in download:
            self.observation['download'] = dict(download, **{field: 'other'})
            self.assertFalse(self.row()['download_verified'])

    def test_changed_subject_or_incomplete_provenance_holds(self):
        for field in self.subject:
            self.observation['final'] = dict(self.proof, **{field: 'wrong'})
            self.assertEqual(self.row()['technical'], 'fail')
        self.observation['final'] = dict(self.proof, attempt='stale')
        self.assertEqual(self.row()['technical'], 'fail')
        self.observation['final'] = dict(self.proof, arch='arm64')
        self.assertEqual(self.row()['technical'], 'fail')
        self.observation['final'] = self.proof
        review = self.observation['review']
        for edit in ({'licences': {}}, {'reviewer': ''}, {'approved': 1}, {'provenance': False},
                     {'archive': 'wrong'}, {'record': 'other'}, {'attempt': 'stale'},
                     {'native_receipt_sha256': '2'*64}, {'date': '2026-02-30'}, {'reference': ''}):
            self.observation['review'] = dict(review, **edit)
            self.assertFalse(self.row()['approved'])
        for missing in ('date', 'reference'):
            self.observation['review'] = {k: v for k, v in review.items() if k != missing}
            self.assertFalse(self.row()['approved'])
        del self.observation['final']
        self.assertEqual(self.row()['technical'], 'not run')

    def test_two_qualified_archives_without_download_and_one_missing_attempt(self):
        expected = example(push=True, native=True)
        receipts = {}
        observations = {}
        artifacts = [dict(name=f'panda-suite-{self.version}.tgz', sha256=self.subject['package'])]
        for (system, arch), target in evidence.build.PLATFORMS.items():
            manifest = dict(python='3.12.16', dependencies={'x': '1'}, readers={'run.py': '2'*64})
            reader = hashlib.sha256(json.dumps(
                [manifest['dependencies'], manifest['readers']], separators=(',', ':')).encode()).hexdigest()
            digest = hashlib.sha256(target.encode()).hexdigest()
            archive = f'validator-{self.version}-{target}.tar'
            artifacts.append(dict(name=archive, sha256=digest))
            receipts[target] = dict(self.receipt, target=target, archive=archive, sha256=digest,
                                    manifest=manifest)
            fields = dict(target=target, archive=digest, reader=reader)
            observations[target] = dict(final=dict(self.proof, os=system, arch=arch, **fields),
                                        review=dict(self.observation['review'], **fields),
                                        prior_failures=['first-run'])
        release = dict(version=self.version, commit=expected['subject'], artifacts=artifacts)

        def report():
            return evidence.distribution_report(ROOT, expected, ROOT, self.subject['record'], observations)

        native_digest = '1'*64

        def native(folder):
            return receipts[folder.name.removeprefix('validator-')], {'sha256': {'receipt.json': native_digest}}

        with patch('scripts.release_parity.verify', return_value=release), \
                patch.object(evidence, 'native_documents', side_effect=native), \
                patch.object(evidence.build, 'final_checks'):
            result = report()
            self.assertTrue(result['pair_complete'])
            self.assertEqual(len(result['targets']), 2)
            for row in result['targets']:
                self.assertFalse(row['download_verified'])
                self.assertEqual(row['prior_failures'], ['first-run'])
            native_digest = '2'*64
            changed = report()
            self.assertTrue(all(r['technical'] == 'fail' and not r['approved'] for r in changed['targets']))
            native_digest = '1'*64
            observations[self.target].pop('review')
            self.assertFalse(report()['pair_complete'])
            observations.pop(self.target)
            result = report()
            self.assertFalse(result['pair_complete'])
            self.assertEqual({row['technical'] for row in result['targets']}, {'pass', 'not run'})
            artifacts[-1]['sha256'] = '0'*64
            with self.assertRaisesRegex(evidence.Hold, 'archive_mismatch'):
                report()
