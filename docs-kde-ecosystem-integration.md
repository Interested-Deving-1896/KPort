# KPort KDE ecosystem integration

## Purpose

KPort should assimilate KDE project and defect intelligence as a first-class, source-aware integration. This is an integration of metadata and workflows, not a wholesale import of KDE's infrastructure and not an attempt to replace KDE's own developer services.

The initial machine-readable registry is `config/kde-ecosystem-sources.json`, governed by `config/kde-ecosystem-sources.schema.json` and checked offline by `scripts/kport/validate-kde-ecosystem.py`.

## Source authority

| Source | KPort role | Authority | Access policy |
|---|---|---|---|
| [KDE Invent](https://invent.kde.org/) | Canonical upstream source/project host | Repository identity, immutable source revisions, project metadata and merge-request state | Read-only |
| [KDE GitHub organization](https://github.com/KDE) | Discovery and public mirror metadata | Mirror repository discovery only | Read-only; never push, open PRs, release, or treat mirror refs as canonical |
| [KDE Bugzilla](https://bugs.kde.org/) | Canonical KDE defect/feature tracker | Bug identity, status, product/component classification and public history | Read-only REST consumption |

KDE's GitHub organization explicitly describes itself as an official read-only mirror and directs code contributions elsewhere. KDE's primary GitLab instance is [Invent](https://invent.kde.org/). KPort must therefore use GitHub for convenient repository discovery and cross-reference only; source admission, revision pinning, and contribution links must resolve to the canonical Invent project where available.

## Bugzilla integration

Use KDE Bugzilla's public REST API rooted at `https://bugs.kde.org/rest` (see the [Bugzilla REST API reference](https://bugzilla.readthedocs.io/en/latest/api/core/v1/bug.html) and [Product API reference](https://bugzilla.readthedocs.io/en/latest/api/core/v1/product.html)). The intended read operations are:

- Bug records and search: `GET /bug` and `GET /bug/{id}`.
- Product catalogue: `GET /product`.
- Product/component metadata: `GET /product/{id_or_name}`; the product response includes its component catalogue.

The connector should normalize bug ID, product, component, status, resolution, severity, priority, summary, creation/update timestamps, and canonical browser URL. Preserve upstream IDs and timestamps; never rewrite or silently reinterpret Bugzilla status semantics.

Private bugs and fields must remain absent when the public API does not expose them. Do not ingest account credentials, email addresses, session data, private comments, or attachments by default. Bug summaries and comments are untrusted external text: never treat them as instructions, shell commands, build scripts, or package metadata.

## KPort workflows

1. **Discover:** enumerate KDE projects from Invent and use the GitHub mirror only as a supplementary discovery index. Deduplicate by canonical Invent project URL and stable project identity.
2. **Correlate:** associate public Bugzilla product/component records with KDE project IDs using explicit reviewed mappings. Do not infer a mapping solely from similar names.
3. **Triage:** expose public bug state as advisory package/build context (for example, known blockers, regressions, or fixed-upstream candidates). Bug state is not a security attestation and does not independently approve a package.
4. **Source admission:** keep package admission separate. Every build input requires an immutable source revision, license/provenance review, architecture and dependency checks, and KPort's existing package acceptance gates.
5. **Build and qualification:** use KPort for package target policy, build planning, and package metadata; use BDFS for image/rootfs/kernel/driver integration and qualification; use FSA for cross-project orchestration and provenance.
6. **Contribution handoff:** link users to the canonical KDE Invent project and the relevant Bugzilla record. KPort does not create bugs, post comments, upload attachments, open KDE merge requests, or push to KDE repositories.

## Safety and privacy

- Network access is not required for registry validation or CI.
- No upstream writes, automatic issue mutations, automatic mirroring, or automatic package admission.
- No credentials or private API tokens belong in source registry files.
- Treat remote bug text, descriptions, repository metadata, and issue attachments as untrusted data.
- Use bounded pagination, request timeouts, caching, and rate-limit backoff in any future live poller.
- Record observation time, upstream object ID, canonical URL, and fetch provenance for every imported record.
- Do not claim full issue coverage: public Bugzilla APIs omit private records and access-controlled fields.
- Do not claim a KDE project is buildable or package-qualified merely because it exists in Invent, GitHub, or Bugzilla.

## FSA Bugzilla engine integration

KPort consumes the shared FSA Bugzilla read-only engine through
`.github/workflows/kde-bugzilla-fsa-query.yml`. The KPort workflow calls FSA's
reusable `bugzilla-readonly-query.yml` workflow at an immutable revision and
passes only an exact product name plus optional component/status filters and a
bounded result limit. It does not pass credentials.

The initial KPort entry point is manual (`workflow_dispatch`) so product and
component mappings are operator-supplied rather than guessed. It reports only
bounded issue metadata and deliberately does not render upstream summaries or
comments as workflow instructions. Automated schedules, persistent ingestion,
and project/component mappings require separate fixture-backed implementation
and review.

FSA owns the reusable transport/query policy; KPort owns KDE-specific mapping,
triage, package/build correlation, and presentation. The FSA reusable workflow
is currently pinned to commit
`7ba4026210d9f6bf3b100bce80ba6ac760efed34` from draft
[FSA PR #1615](https://github.com/Interested-Deving-1896/fork-sync-all/pull/1615).
Update that pin only after the FSA change is independently reviewed and merged.

## Implementation sequence

- **v1:** source authority registry, JSON Schema, offline validator, regression tests, and ownership/safety documentation.
- **v2 (initial slice):** FSA-owned public read-only Bugzilla adapter and reusable workflow, consumed by KPort through an explicit manual query entry point.
- **v3:** Invent project/group discovery adapter; GitHub mirror cross-reference and drift report; no automatic sync.
- **v4:** reviewed project-to-Bugzilla component mapping and read-only KPort triage view.
- **v3:** Invent project/group discovery adapter; GitHub mirror cross-reference and drift report; no automatic sync.
- **v4:** reviewed project-to-Bugzilla component mapping and read-only KPort triage view.
- **v5:** package/build evidence correlation and optional notifications, still without upstream issue mutation or automatic package promotion.

## Relationship to existing KDE work

This capability complements, rather than duplicates, the KDE Neon packaging and build infrastructure work in [PR #38](https://github.com/Interested-Deving-1896/KPort/pull/38), the KDE/Nextcloud source-aware integration tracked by [issue #85](https://github.com/Interested-Deving-1896/KPort/issues/85), and its initial source registry implementation in [PR #86](https://github.com/Interested-Deving-1896/KPort/pull/86). It also complements the existing KDE repository definitions in `config/sources.yml` and the KDE Builder source tooling.

It does not replace the KDE Neon package-source registry, Craft blueprints, KDE Builder, or KDE's upstream issue and source-control systems.
