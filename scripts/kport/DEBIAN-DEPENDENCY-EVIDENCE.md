# Debian dependency evidence parser

`scripts/kport/debian_dependency_evidence.py` is a read-only parser for `debian/control` dependency fields. It emits structured evidence without choosing alternatives, dropping version constraints, translating package names, resolving repositories, or changing generated pacscripts.

## Usage

```sh
python3 scripts/kport/debian_dependency_evidence.py debian/control
python3 -m unittest tests.test_debian_dependency_evidence
```

The JSON contract is `kport.debian-dependency-evidence/v1`. Each comma-separated dependency group retains its raw expression and every `|` alternative. Each atom retains package name, architecture qualifier, version operator and version (including epochs, Debian revisions and tilde prereleases), architecture restrictions, and build profiles. Alternative groups are marked `unresolved`; the parser never selects one.

This first safe evidence layer does not replace the legacy generator's dependency translation; Pacstall alternative-resolution policy remains to be designed. No package recipes, source pins, dependency maps, or generated artifacts are modified.
