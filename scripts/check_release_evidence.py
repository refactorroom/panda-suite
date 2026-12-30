"""Compare independently frozen policy and redacted v1 exports offline.

Run python scripts/check_release_evidence.py --expected EXPECTED.json
--receipts RECEIPTS.json --root ARTIFACTS using a private, immutable directory.
Both documents have the closed shapes below. 'subject' is the SHA tested by
the checks. 'repository' has the exact name and numeric ID. 'rules_sha256'
identifies the effective rules. Supply the full required checks and approved
reviewers in the expectation and their exact observations in the receipts.
Check names are normalized job IDs, with validator-<target> for matrix jobs.

For pull_request include that section with optional result for a landed PR.
For push use only 'push', with protected ref, before, after and the landed PR
as 'promotion'. Tested parents always describe a merge. Result parents describe
the actual method. 'manifest_sha256' pins the reviewed change list with modes.
Policy-only stages name the sole policy path. Recovery requires its frozen base
policy. Use a separate comparison per stage and a new expectation on movement.

The expectation has 'pins' and receipts have 'manifest', each a list of FILE
records. Pin the original redacted observation.json (the same normalized
observation without the manifest). When validators are required, also pin all
seven native job outputs per validator-<target> directory and include the
'validators' section. This is mandatory on final main. Source uses build.py's
hosted identity, with decimal strings for run and attempt.

A consistent pair can be fabricated together. Authenticate both exports and
review the policy, ancestry, hosted provenance and rights independently.
No result grants release authority. Exit 0 consistent, 1 hold, 2 invalid.
"""

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tarfile
import tempfile

if not __package__:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.catalog import unique
from validator import build, lanes

SHA = r"(?!0{40}$)[a-f0-9]{40}"
DIGEST = r"[a-f0-9]{64}"
NAME = r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
TEXT = r"\S(?:[^\r\n]*\S)?"
REPOSITORY = dict(name=NAME, id=int)
FILE = dict(path=TEXT, bytes=int, sha256=DIGEST)
CHECK = dict(name=TEXT, producer_id=int, sha=SHA, conclusion=TEXT, workflow=TEXT,
             run_id=int, attempt=int, environment=TEXT)
SOURCE = dict(commit=SHA, repository=NAME, workflow=TEXT, run=r"[1-9][0-9]*",
              attempt=r"[1-9][0-9]*", environment=TEXT)
VALIDATORS = dict(source=SOURCE, base_sha256=DIGEST)
RESULT = dict(sha=SHA, tree=SHA, method=TEXT, parents=[SHA], next_base_with_head=[SHA])
PR = dict(number=int, base_repo=REPOSITORY, head_repo=REPOSITORY, target=TEXT, source=TEXT,
          base=SHA, head=SHA, merge_base=SHA, tested=SHA, tested_parents=[SHA], tree=SHA,
          role=TEXT, paths=int, manifest_sha256=DIGEST, base_inventory=DIGEST, destination=DIGEST,
          base_policy_sha256=DIGEST, tested_policy_sha256=DIGEST, policy_approved=bool,
          author_id=int, approvals=[dict(reviewer_id=int, head=SHA)], threads_resolved=bool)
COMMON = dict(schema_version=int, event=TEXT, repository=REPOSITORY, subject=SHA,
              checks=[CHECK], rules_sha256=DIGEST)
TARGETS = tuple(build.STANDALONE)
JOBS = {'validator-parity', *('validator-' + t for t in TARGETS)}
MIB = 1024 * 1024


class Hold(Exception):
    """A well-formed observation conflicts with a required fact."""


def match(condition, reason):
    if not condition:
        raise Hold(reason)


def valid(condition):
    if not condition:
        raise ValueError("invalid input")


def shape(value, spec):
    if isinstance(spec, dict):
        valid(type(value) is dict and value.keys() == spec.keys())
        for key, field in spec.items():
            shape(value[key], field)
    elif isinstance(spec, list):
        valid(type(value) is list and 0 < len(value) <= 256)
        for item in value:
            shape(item, spec[0])
    elif spec is int:
        valid(type(value) is int and 0 < value < 2**63)
    elif spec is bool:
        valid(type(value) is bool)
    else:
        valid(isinstance(value, str) and len(value) <= 512 and value.isprintable()
              and re.fullmatch(spec, value))


def document(data, files):
    valid(type(data) is dict and data.get('event') in ('pull_request', 'push'))
    event = data['event']
    section = data.get(event)
    valid(type(section) is dict)
    pr = section if event == 'pull_request' else section.get('promotion')
    valid(type(pr) is dict)
    route = dict(PR)
    if 'result' in pr:
        route['result'] = RESULT
    if pr.get('role') == 'policy':
        route['policy_path'] = TEXT
    spec = dict(COMMON)
    spec[event] = route if event == 'pull_request' else dict(
        ref=TEXT, before=SHA, after=SHA, protected=bool, promotion=route)
    if files:
        spec[files] = [FILE]
    if 'validators' in data or (event == 'push' and pr.get('role') != 'policy'):
        spec['validators'] = VALIDATORS
    shape(data, spec)
    valid(data['schema_version'] == 1)


def route_check(data, pr):
    repo = data['repository']
    match(repo == pr['base_repo'] == pr['head_repo'], 'repository')
    main = pr['target'] == 'main'
    match((main and pr['source'] == 'dev') or
          (pr['target'] == 'dev' and re.fullmatch(r'feature/[A-Za-z0-9][A-Za-z0-9._/-]*', pr['source'])
           and not any(s in pr['source'] for s in ('..', '//', '/.'))
           and not pr['source'].endswith(('/', '.', '.lock'))), 'branch')
    base, head, tested = pr['base'], pr['head'], pr['tested']
    match(len({base, head, tested}) == 3 and pr['merge_base'] == base
          and pr['tested_parents'] == [base, head], 'ancestry')
    reviewers = {a['reviewer_id'] for a in pr['approvals']}
    match(pr['threads_resolved'] and pr['author_id'] not in reviewers
          and len(reviewers) == len(pr['approvals'])
          and all(a['head'] == head for a in pr['approvals']), 'review')
    role = pr['role']
    same_policy = pr['base_policy_sha256'] == pr['tested_policy_sha256']
    match(pr['policy_approved'], 'unapproved_policy')
    if role == 'policy':
        match(pr['paths'] == 1 and pr['policy_path'] == 'tests/baselines/exceptions.json'
              and pr['base_inventory'] == pr['destination'] and not same_policy, 'policy_delta')
    else:
        match(role == 'content' or (not main and role in ('transition', 'recovery')), 'stage')
        match(same_policy or role == 'transition', 'policy_changed')
    if 'result' in pr:
        result = pr['result']
        merge = result['method'] == 'merge'
        match(result['method'] in ('merge', 'squash') and result['sha'] not in (base, head, tested)
              and result['tree'] == pr['tree']
              and result['parents'] == ([base, head] if merge else [base])
              and result['next_base_with_head'] == [head if merge else base], 'merge_result')
    if data['event'] == 'push':
        push = data['push']
        match(main and 'result' in pr and push['protected'] and push['ref'] == 'refs/heads/main'
              and push['before'] == base and push['after'] == data['subject'] == pr['result']['sha'],
              'protected_result')
        return 'refs/heads/main'
    match(data['subject'] == tested, 'tested_sha')
    return f"refs/pull/{pr['number']}/merge"


def check_jobs(data, ref):
    jobs = {c['name']: c for c in data['checks']}
    match(len(jobs) == len(data['checks']), 'duplicate_check')
    repo = data['repository']['name']
    workflow = f'{repo}/.github/workflows/tests.yml@{ref}'
    runs = {}
    for name, check in jobs.items():
        match(check['sha'] == data['subject'] and check['conclusion'] == 'success', 'check_result')
        key = check['workflow']
        match(key.startswith(repo + '/.github/workflows/') and key.endswith('@' + ref), 'workflow_ref')
        identity = check['run_id'], check['attempt'], check['environment']
        match(runs.setdefault(key, identity) == identity, 'mixed_runs')
        if name in JOBS or name in ('python', 'node', 'consumer'):
            match(key == workflow and check['environment'] == 'github-hosted', 'tests_workflow')
    if 'validators' in data:
        match(JOBS <= jobs.keys(), 'missing_validator_job')
        run, attempt, _ = runs[workflow]
        origin = dict(repository=repo, commit=data['subject'], workflow=workflow,
                      run=str(run), attempt=str(attempt), environment='github-hosted')
        match(data['validators'] == dict(source=origin, base_sha256=lanes.BASE_DIGEST), 'validator_source')
    else:
        match(not JOBS.intersection(jobs), 'missing_validators')
    return jobs


def decode(raw):
    def reject(_):
        raise ValueError("invalid numeric value")

    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique,
                      parse_float=reject, parse_constant=reject)


def exact_name(fd, name):
    # Check actual spelling even on case-insensitive filesystems.
    with os.scandir(fd) as entries:
        valid(any(item.name == name for item in entries))


def private_file(path, limit, seen, exact=None):
    """Open a canonical regular file without traversing symlinks or special files."""
    path = path.absolute()
    valid('..' not in path.parts and path.resolve() == path)
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for i, part in enumerate(path.parts[1:-1], 1):
            if exact and i >= len(exact.parts):
                os.stat(part, dir_fd=fd, follow_symlinks=False)
                exact_name(fd, part)
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
        if exact:
            exact_name(fd, path.name)
        valid(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit)
        handle = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    finally:
        os.close(fd)
    with os.fdopen(handle, 'rb') as stream:
        key = info.st_dev, info.st_ino
        valid(os.path.samestat(info, os.fstat(handle)) and key not in seen)
        seen.add(key)
        raw = stream.read(limit + 1)
        valid(len(raw) == info.st_size)
        return raw


def validator_files(target):
    return [f'validator-{target}/{name}' for name in (
        f'validator-{build.version()}-{target}.tar', 'receipt.json', 'packed.tap',
        'absent.tap', 'lanes.json', 'bundled.tap', 'node-only.tap')]


def snapshot(root, expected, observed, scratch, seen):
    """Hash the entire allowed union before comparison. Helpers reopen only the snapshot."""
    limits = {'observation.json': MIB}
    for target in TARGETS:
        for name in validator_files(target):
            limits[name] = (256 if name.endswith('.tar') else 4) * MIB
    pins = {}
    for records in (expected['pins'], observed['manifest']):
        valid(all(r['path'] in limits and r['bytes'] <= limits[r['path']] for r in records))
        valid(len({r['path'] for r in records}) == len(records))
    names = {r['path'] for r in expected['pins'] + observed['manifest']}
    for name in sorted(names):
        try:
            raw = private_file(root / name, limits[name], seen, exact=root)
        except FileNotFoundError:
            continue
        pins[name] = dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        path = scratch / name
        path.parent.mkdir(mode=0o700, exist_ok=True)
        path.write_bytes(raw)
    required = set(limits) if 'validators' in expected else {'observation.json'}
    match(set(pins) == names == required, 'missing_or_extra_artifact')
    for records in (expected['pins'], observed['manifest']):
        match({r['path']: r for r in records} == pins, 'file_binding')
    original = decode((scratch / 'observation.json').read_bytes())
    document(original, None)
    match(original == {k: v for k, v in observed.items() if k != 'manifest'}, 'original_export')


def bounded_tar(path):
    # No compression, links, sparse files or unbounded metadata before native readers.
    with path.open('rb') as stream:
        for _ in range(4096):
            block = stream.read(512)
            if block == bytes(512):
                valid(not any(stream.read()))
                break
            entry = tarfile.TarInfo.frombuf(block, 'utf-8', 'strict')
            valid(entry.type in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.XHDTYPE)
                  and 0 <= entry.size <= (65536 if entry.type == tarfile.XHDTYPE else 128 * MIB))
            if entry.type == tarfile.XHDTYPE:
                # Native Python tar exports use PAX timestamps and long paths.
                # Reject size overrides and sparse extensions before tarfile parses them.
                payload = stream.read(entry.size)
                valid(all(re.fullmatch(rb'[0-9]+ (?:mtime|path|linkpath)=[^\x00\n]+', line)
                          for line in payload.splitlines()))
                stream.seek(-entry.size, 1)
            stream.seek((entry.size + 511) // 512 * 512, 1)
        else:
            raise ValueError("too many members")
    names = set()
    with tarfile.open(path, 'r:') as archive:
        for member in archive:
            name = member.name
            valid(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE) and member.sparse is None
                  and 0 <= member.size <= 128 * MIB and name.casefold() not in names
                  and '\\' not in name and not {'', '.', '..'}.intersection(name.split('/')))
            names.add(name.casefold())


def native_documents(folder):
    receipt = decode((folder / 'receipt.json').read_bytes())
    valid(isinstance(receipt, dict) and isinstance(receipt.get('manifest'), dict))
    manifest = receipt['manifest']
    mappings = [receipt.get('inputs'), manifest.get('dependencies'), manifest.get('readers')]
    valid(all(isinstance(m, dict) and m for m in mappings))
    valid(all(isinstance(k, str) and k.strip() for m in mappings for k in m))
    inputs, deps, readers = (dict.fromkeys(m, pattern) for m, pattern in zip(mappings, (DIGEST, TEXT, DIGEST)))
    source = dict(local=bool) if receipt.get('source') == {'local': True} else SOURCE
    shape(receipt, dict(target=TEXT, source=source, builder=DIGEST, inputs=inputs, archive=TEXT,
                        sha256=DIGEST, bytes=int, dependency_digest=DIGEST, redistribution=TEXT,
                        manifest=dict(version=TEXT, platform=TEXT, python=TEXT, dependencies=deps, readers=readers),
                        licences={k: DIGEST for k in ('LICENSE', 'NOTICES.txt', 'lib/python3.12/LICENSE.txt')},
                        tests=int, packed=DIGEST, absent=DIGEST))
    proof = decode((folder / 'lanes.json').read_bytes())
    shape(proof, dict(target=TEXT, tests=int, sha256={
        k: DIGEST for k in ('receipt.json', 'node-only.tap', 'bundled.tap')}))
    return receipt, proof


def verify_native(root, source):
    for target in TARGETS:
        folder = root / ('validator-' + target)
        receipt, proof = native_documents(folder)
        match(receipt['source'] == source, 'native_source')
        archive = root / validator_files(target)[0]
        match(receipt['target'] == proof['target'] == target and receipt['archive'] == archive.name,
              'native_target')
        try:
            lanes.run('check', target, folder)
        except ValueError:
            raise Hold('ordered_lanes') from None
        bounded_tar(archive)
    try:
        build.verify_pair(root, source)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, tarfile.TarError):
        raise Hold('native_parity') from None


def compare(expected, observed, scratch):
    event = expected['event']
    match(event == observed['event'] and expected['repository'] == observed['repository'], 'event_or_repo')
    match(expected['subject'] == observed['subject'], 'subject')
    match(expected['rules_sha256'] == observed['rules_sha256'], 'rules')

    def jobs(data):
        pr = data[event] if event == 'pull_request' else data[event]['promotion']
        return check_jobs(data, route_check(data, pr))

    match(jobs(expected) == jobs(observed), 'required_checks')
    match(expected[event] == observed[event], 'reviewed_route')
    match(expected.get('validators') == observed.get('validators'), 'validator_binding')
    if 'validators' in expected:
        verify_native(scratch, expected['validators']['source'])


def target_report(version, subject, receipt, observation):
    """Join one verified native receipt with independently collected post-build evidence."""
    valid(isinstance(observation, dict) and
          observation.keys() <= {'final', 'review', 'download', 'prior_failures'})
    target = subject['target']
    final = observation.get('final')
    technical = 'not run'
    if final is not None:
        valid(isinstance(final, dict))
        technical = 'incomplete'
        if final.keys() >= subject.keys() | {'os', 'arch', 'tap'}:
            technical = 'fail'
            if (final.keys() == subject.keys() | {'os', 'arch', 'tap'}
                    and all(final[k] == v for k, v in subject.items())
                    and build.PLATFORMS.get((final['os'], final['arch'])) == target
                    and isinstance(final['tap'], str)):
                try:
                    build.final_checks(final['tap'], target, subject['package'])
                except ValueError:
                    pass
                else:
                    technical = 'pass'
    review = observation.get('review', {})
    valid(isinstance(review, dict))
    reviewer = review.get('reviewer')
    reference = review.get('reference')
    try:
        reviewed = date.fromisoformat(review.get('date')).isoformat()
    except (TypeError, ValueError):
        reviewed = None
    approved = (review.keys() == subject.keys() | {
                    'reviewer', 'date', 'reference', 'approved', 'provenance', 'licences'}
                and reviewed is not None and reviewed == review['date']
                and isinstance(reference, str) and bool(re.fullmatch(TEXT, reference))
                and isinstance(reviewer, str) and bool(re.fullmatch(TEXT, reviewer))
                and review.get('approved') is True and review.get('provenance') is True
                and review.get('licences') == receipt['licences']
                and all(review.get(k) == v for k, v in subject.items()))
    download = observation.get('download')
    expected = dict(release_tag='v' + version, archive=receipt['archive'], sha256=subject['archive'])
    failures = observation.get('prior_failures', [])
    if failures != []:
        shape(failures, [TEXT])
    return dict(**subject, version=version, archive_name=receipt['archive'],
                native=receipt['source'], interpreter=receipt['manifest']['python'],
                platform=dict(os=final.get('os'), arch=final.get('arch')) if final else None,
                technical=technical, approved=approved, reviewer=reviewer,
                review_date=reviewed, review_reference=reference,
                controls=dict(source_parity='pass', mandatory_absence='pass',
                              final_relocation_and_parity=technical),
                licence_digests=receipt['licences'], download_verified=download == expected,
                prior_failures=failures, evidence=validator_files(target),
                final_tap_sha256=(hashlib.sha256(final['tap'].encode()).hexdigest()
                                  if final and isinstance(final.get('tap'), str) else None))


def distribution_report(root, expected, bundle, checksum, observations):
    """Called only after compare() verified the hosted pair and immutable snapshot."""
    from scripts.release_parity import verify
    valid('validators' in expected and expected['event'] == 'push')
    release = verify(bundle, checksum)
    version = release['version']
    match(release['commit'] == expected['subject'] and version == build.version(), 'release_source')
    valid(isinstance(observations, dict) and observations.keys() <= set(TARGETS))
    digests = {r['name']: r['sha256'] for r in release['artifacts']}
    rows = []
    for target in TARGETS:
        receipt, proof = native_documents(root / ('validator-' + target))
        info = receipt['manifest']
        match(digests.get(receipt['archive']) == receipt['sha256'], 'archive_mismatch')
        readers = json.dumps([info['dependencies'], info['readers']], separators=(',', ':')).encode()
        subject = dict(target=target, source=release['commit'], record=checksum,
                       native_receipt_sha256=proof['sha256']['receipt.json'],
                       archive=receipt['sha256'], package=digests[f'panda-suite-{version}.tgz'],
                       reader=hashlib.sha256(readers).hexdigest())
        rows.append(target_report(version, subject, receipt, observations.get(target, {})))
    return dict(targets=rows, pair_complete=all(r['technical'] == 'pass' and r['approved'] for r in rows))


def main(argv=None):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for name in ('expected', 'receipts', 'root'):
        parser.add_argument('--' + name, required=True, type=Path)
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--record-sha256')
    parser.add_argument('--observations', type=Path)
    args = parser.parse_args(argv)
    options = (args.bundle, args.record_sha256, args.observations)
    report = None
    subject = None
    try:
        root = args.root.absolute()
        valid(root.resolve(strict=True) == root and root.is_dir()
              and root.stat().st_uid == os.geteuid() and not root.stat().st_mode & 0o077)
        seen = set()
        expected = decode(private_file(args.expected, MIB, seen))
        observed = decode(private_file(args.receipts, MIB, seen))
        document(expected, 'pins')
        document(observed, 'manifest')
        subject = expected['subject']
        with tempfile.TemporaryDirectory(dir=Path('/tmp').resolve()) as tmp:
            scratch = Path(tmp)
            snapshot(root, expected, observed, scratch, seen)
            compare(expected, observed, scratch)
            if any(o is not None for o in options):
                valid(all(options))
                observations = decode(private_file(args.observations, MIB, seen))
                report = distribution_report(scratch, expected, args.bundle,
                                             args.record_sha256, observations)
                match(report['pair_complete'], 'final_pair_incomplete')
    except Hold as exc:
        code, reasons = 1, [str(exc)]
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, OverflowError, tarfile.TarError, EOFError):
        code, reasons = 2, ['invalid_input']
    else:
        code, reasons = 0, []
    print(json.dumps(dict(schema_version=1, subject=subject, status=('consistent', 'hold', 'invalid')[code],
                          reasons=reasons, authority_verified=False,
                          **({'distribution': report} if report is not None else {}), release_decision='HOLD')))
    return code


if __name__ == '__main__':
    sys.exit(main())
