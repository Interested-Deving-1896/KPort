# Qt 7 / KDE 7 / KF7 experimental source lane

KPort provides read-only upstream Git-ref discovery and deterministic, evidence-gated planning for FSA's experimental lane. It does not assume the projects release together or that matching major numbers imply ABI or dependency compatibility.

## Commands

```sh
python3 -m lib.build.kde_experimental_staging discover --config config/kde-experimental-staging.json
python3 -m lib.build.kde_experimental_staging plan --discovery discovery.json --selections selections.json
```

Discovery runs `git ls-remote --heads --tags --refs` against HTTPS origins only. Every returned ref is paired with its immutable Git object ID. A successful empty result is `absent`; transport or command errors are `unknown`. The engine never invents tags, versions or release dates and never chooses a "latest" ref automatically.

A plan requires an exact discovered ref for every configured project and an explicit compatibility attestation with evidence. It is deterministic and marks build, staging, publication, deployment and upstream writes disabled.

## Full-catalog handoff

The authoritative source catalog can be converted into a complete discovery configuration without hand-maintaining a second repository list:

```sh
python3 -m lib.build.kde_experimental_staging catalog-config \\
  --catalog qt-kde-source-catalog.json \\
  --output config/qt-kde-full-discovery.json
```

The generated configuration namespaces projects as `qt/<identifier>` and `kde/<identifier>`, carries forward origin, publisher, dependency state, metadata provenance, lifecycle, branch groups and per-layer dependency declarations, and preserves unresolved KDE default branches and generic dependency graphs as `null` rather than pretending they are empty. It rejects duplicate project keys, unsafe origins and malformed dependency metadata.

The KDE archive parser ingests the distinct `projects-invent/**/metadata.yaml`, `branch-groups.yaml`, `kde-dependencies/kde-dependencies-<layer>`, and `kde-dependencies/third-party-dependencies` inputs. It resolves branch groups using exact repository-path matches followed by the longest wildcard-prefix match, and retains dependency branch selectors, dependent-branch selectors, exclusions, and unresolved/external edges in per-layer profiles. This is a metadata join, not yet an effective dependency-closure solver: it does not calculate the transitive build set for a selected branch group or resolve all external package dependencies. Missing archive inputs remain unavailable, not empty.

The generated catalog is a source inventory, not a compatibility matrix or proof that every listed project belongs to the Qt 7/KDE 7 generation. Release-family selection and compatibility evidence remain explicit per-project decisions. The live official Invent archive still needs to be fetched, pinned, hashed, and validated end-to-end before this joined metadata can be treated as a verified current snapshot.

## Current boundary

This slice implements read-only discovery, metadata ingestion and plan generation with mocked regression tests. It does not fetch source trees, compile packages, convert package formats, create repository metadata, publish packages or deploy systems. Those stages require separate KPort build adapters and FSA authorization/promotion controls. Keep all future artifacts and caches in a lane-specific namespace, separate from KF5 and KF6.

The checked-in KDE Frameworks and Plasma origins are representative pilot repositories (`kcoreaddons` and `plasma-workspace`), not complete project catalogs. Full qualification must expand discovery to the selected KF and Plasma module/dependency graph; a single repository's refs are not evidence for the entire generation.
