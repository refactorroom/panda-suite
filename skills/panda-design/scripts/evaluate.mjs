import { asset, invalid, digest } from './contract.mjs';
const rubric = asset('evaluators/rubric');
const critical = (r) => rubric.critical.includes(r.severity);
export function manifest(bundle) {
  const { contract: c, components, flows } = bundle;
  const criteria = [...components, ...flows].flatMap(({ id: subject }) =>
    Object.entries(rubric.categories).map(([category, rule]) => {
      const kind =
        rule.kind === 'visual' && c.quality.visual_regression === 'disabled'
          ? 'manual'
          : rule.kind;
      return { ...rule, kind, id: subject + '/' + category, subject, category };
    }),
  );
  return {
    criteria,
    digest: digest([bundle.digest, rubric]),
    evaluator: rubric.version,
    quality: c.quality,
  };
}
export function decision(score, threshold, blocking, incomplete) {
  if (blocking) return 1;
  if (incomplete || score === null) return 3;
  return score < threshold ? 1 : 0;
}
export function evaluate(bundle, evidence) {
  const { criteria, digest: hash, evaluator, quality } = manifest(bundle);
  const { verification: v, exceptions = [] } = bundle.contract;
  const fresh =
    v &&
    evidence.digest === hash &&
    evidence.evaluator === evaluator &&
    evidence.revision === v.revision &&
    evidence.environment === v.environment;
  const records = new Map(),
    ids = new Set(criteria.map((c) => c.id));
  for (const r of evidence.results) {
    if (!ids.has(r.id) || records.has(r.id))
      invalid('evidence', '/results', 'Use unique manifest IDs');
    if (
      (r.status === 'fail' && (!r.severity || !r.remediation)) ||
      (r.status !== 'fail' && critical(r))
    )
      invalid(
        'evidence',
        '/results',
        'Report failures with severity and remedy',
      );
    records.set(r.id, r);
  }
  // Application edits change revision. Nothing else can change during a repair series.
  const scope = digest([
    {
      ...bundle,
      digest: undefined,
      contract: {
        ...bundle.contract,
        verification: { ...v, revision: undefined },
      },
    },
    rubric,
  ]);
  const today = new Date().toISOString().slice(0, 10);
  const findings = criteria.map((c) => {
    const r = records.get(c.id);
    const approval = exceptions.find(
      (e) =>
        e.rule === c.category && e.scope === c.subject && e.expires >= today,
    );
    const complete =
      fresh &&
      r &&
      (c.kind === 'manual' ? r.reviewer : r.command && r.exit !== undefined);
    const matches =
      c.kind !== 'visual' ||
      (v?.visual &&
        ['baseline', 'tolerance', 'masks'].every(
          (k) => r?.[k] === v.visual[k],
        ));
    let status = 'unverified';
    if (fresh && r) {
      if (r.status === 'fail') {
        // Report blockers even if their documentation is incomplete.
        if (critical(r) || c.mandatory || (complete && matches))
          status = 'fail';
      } else if (r.status === 'excluded') {
        if (approval && !c.mandatory && c.kind !== 'visual')
          status = 'excluded';
      } else if (complete && matches && (c.kind === 'manual' || r.exit === 0))
        status = 'pass';
    }
    return {
      ...c,
      ...r,
      reported: r?.status,
      status,
      approval,
      verification:
        status === 'unverified' || (status === 'fail' && !(complete && matches))
          ? 'Collect current ' + c.kind + ' evidence'
          : 'recorded',
    };
  });
  const breakdown = {};
  // Keep the weighted sum as a fraction until after the gate comparison.
  let earned = 0n,
    denominator = 1n,
    possible = 0n;
  for (const [name, { weight }] of Object.entries(rubric.categories)) {
    const rows = findings.filter(
      (f) => f.category === name && f.status !== 'excluded',
    );
    const passed = rows.filter((f) => f.status === 'pass').length;
    breakdown[name] = { passed, applicable: rows.length, weight };
    if (rows.length) {
      const count = BigInt(rows.length);
      possible += BigInt(weight);
      earned = earned * count + BigInt(weight) * BigInt(passed) * denominator;
      denominator *= count;
    }
  }
  const total = denominator * possible;
  const points = 100n * earned;
  const score = total ? Number(points) / Number(total) : null;
  const exit = decision(
    total ? points : null,
    BigInt(quality.minimum_score) * total,
    findings.some((f) => f.status === 'fail' && (f.mandatory || critical(f))),
    findings.some((f) => f.status === 'unverified'),
  );
  return {
    exit,
    verdict: ['pass', 'fail', 'invalid', 'incomplete'][exit],
    score: score === null ? null : Number(score.toFixed(2)),
    breakdown,
    findings,
    digest: hash,
    evaluator,
    verification: v,
    evidenceCurrent: Boolean(fresh),
    scope,
    quality,
  };
}
// History starts with the baseline. Never mutate reports or apply a patch here.
export function repair(history, limit) {
  if (!Array.isArray(history) || history.length > 3) return false;
  for (let i = 0; i < history.length; i++)
    if (!Object.hasOwn(history, i)) return false;
  const current = history.at(-1);
  if (
    !Number.isInteger(limit) ||
    limit > 3 ||
    history.length > limit ||
    !current?.scope ||
    history.some(
      (r) =>
        r?.scope !== current.scope ||
        r.verdict !== 'fail' ||
        r.evidenceCurrent !== true ||
        !Array.isArray(r.findings) ||
        r.findings.some(f => !f?.id || !['pass', 'fail', 'excluded'].includes(f.status) ||
          (f.status === 'fail' && !f.severity)) ||
        r.quality?.max_repair_iterations !== limit ||
        !r.findings.some((f) => f.status === 'fail') ||
        r.findings.some(
          (f) => f.status === 'unverified' || f.verification !== 'recorded',
        ),
    )
  )
    return false;
  const failed = (r) => r.findings.filter((f) => f.status === 'fail');
  const key = (r) =>
    JSON.stringify(
      failed(r)
        .map((f) => [f.id, f.severity])
        .sort(),
    );
  // A mandatory stop at any earlier attempt remains terminal.
  const seen = new Set();
  return history.every((report, index) => {
    const signature = key(report);
    if (seen.has(signature)) return false;
    seen.add(signature);
    if (!index) return true;
    const prior = failed(history[index - 1]);
    return failed(report).every(
      f => !critical(f) || prior.some(p => p.id === f.id && p.severity === f.severity),
    );
  });
}
