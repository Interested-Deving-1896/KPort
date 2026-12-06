# Periodic Qt and KDE upstream release monitoring

KPort polls official upstream Git refs independently for Qt and KDE. The scheduled GitHub Actions workflow runs daily at 05:23 UTC and can also be started manually. It records branch/tag refs and immutable Git object IDs, classifies prerelease tags (alpha, beta, release candidate) separately from stable tags, and archives a JSON observation report for 90 days.

## Monitored pilot repositories

The initial set includes Qt repositories: qtbase, qtdeclarative, qttools, qtwayland and qtshadertools; and KDE repositories: extra-cmake-modules, kcoreaddons, plasma-workspace and kpipewire. These are representative probes, not the complete Qt/KDE source catalogs. Expand the list from authoritative upstream project and dependency metadata before claiming full coverage.

## Release policy

- Qt and KDE are polled independently; no synchronized release schedule is assumed.
- A tag or branch is evidence only for the repository where it was observed.
- No Qt 7, KDE 7, KF7 release date or version is fabricated or presumed to exist.
- A Qt major-version tag does not establish KDE/Frameworks/Plasma compatibility.
- Discovery does not automatically select a latest release or trigger a build.
- Network failures are recorded as unknown, not absent.
- Upstream repositories are read-only; the workflow has contents: read.
- Build, package, staging, publication and deployment remain disabled.

## Connecting to the migration engine

The report is the upstream observation input for the compatibility resolver. A later resolver stage must combine independently pinned refs with KDE project metadata, Qt module dependencies, toolchain/ABI constraints, supported base distributions and architecture data. Only a reviewed compatibility decision may produce a plan. Source fetch/build should then consume the exact pinned refs, not re-resolve a moving branch.

## Activation

GitHub scheduled workflows execute from the repository default branch. This workflow becomes a recurring daily poll after its PR is merged to the default branch. Until then, it can be tested from the PR and manually run where GitHub permits.

The monitor retains the last successful observation using a GitHub Actions cache and reports newly observed or moved tags on subsequent polls. It also highlights tag names that look like target major 7 candidates; these are discovery hints only and require upstream release metadata and compatibility review. The first successful run initializes the baseline rather than treating every existing tag as newly released.


## Full-catalog polling

The source catalog is generated from the Qt supermodule and KDE Invent repo-metadata. Scheduled and manually dispatched runs pass the generated catalog to the ref poller, so the poller can inspect every catalog entry rather than only the nine-repository pilot. The poller uses bounded concurrency (default eight workers; maximum 32) and retains per-project unknown status on transport failures.

Pull-request and branch-push validation deliberately stays on the nine-repository pilot to avoid launching more than a thousand upstream Git queries for every code change. Full-catalog polling runs only on the daily schedule or manual dispatch. The workflow timeout is 60 minutes for the full inventory. A baseline is updated only after a successful scheduled/manual run.
