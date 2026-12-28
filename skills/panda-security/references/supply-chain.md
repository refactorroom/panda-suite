# Dependencies, CI/CD and infrastructure

Trace inputs to affected identities, secrets, artifacts and deployments.

- Dependencies — resolved origin, lock, transitive path, hooks, integrity,
  provenance and advisories. Include dev tools running in privileged CI.
- Events — fork and branch trust, actual trigger, checkout ref, arguments,
  caches and execution before secret access.
- Authority — effective token, cloud and OIDC grants, claim constraints,
  approvals, reusable actions and mutable refs in context.
- Release — artifact trust, signing, protected inputs, provenance,
  credentials and destination access.
- Containers — context, secrets, image source, sockets, volumes, user,
  capabilities and exposed services. Root alone proves no exploit.
- Infrastructure — IAM and resource policies, ingress, secrets, state,
  defaults, environment separation and provisioning rights.

Distinguish hardening from vulnerabilities. Static review grants no runs,
builds, downloads, provisioning or cloud calls. Scans and optional
[Scorecard](https://github.com/ossf/scorecard) provide limited evidence.
Never assume permission to query private repositories.
