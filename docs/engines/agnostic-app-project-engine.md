# Agnostic Application Project Engine — KPort adapter

## Purpose

KPort consumes the shared Agnostic Application Project manifest and converts validated project metadata and BDFS build outputs into reproducible KPort/Pacstall package definitions. KPort remains the package/repository and dependency-resolution authority; it does not become a second build system.

## ProjectCenter target

Initial upstream: [Interested-Deving-1896/apps-projectcenter](https://github.com/Interested-Deving-1896/apps-projectcenter), branch `master`. It is GNUstep ProjectCenter, an IDE implemented with Objective-C and GNUstep makefiles. It contains Framework and Modules subprojects and module categories including Editors, Parsers, Debuggers, Preferences and Projects. Upstream documentation requires GNUstep core. The upstream `COPYING` declares GPL-3.0; preserve notices and package license metadata accordingly.

## KPort responsibilities

- Import and validate the shared project manifest and pinned source provenance.
- Map project dependencies to KPort package dependencies and build/runtime/test scopes.
- Generate Pacstall packaging metadata from a reviewed build recipe, not by executing arbitrary project-provided commands.
- Consume BDFS build artifacts or invoke a registered reproducible build backend where policy permits.
- Generate architecture-specific package variants only where the artifact ABI and dependency closure are verified.
- Record source revision, patches, build environment, license expression, artifact hashes and package metadata.
- Run package validation, install/remove tests in disposable environments, and repository-index validation before publication.

## GNUstep package profile

The initial profile should model GNUstep core as a build/runtime dependency as appropriate to the selected packaging split, GNUstep make as a build dependency, and ProjectCenter's Framework/Modules subprojects as one source build with explicit output/package boundaries. Do not invent package names or versions: resolve them from the active KPort package database and target distribution.

## Shared contract and safety

The canonical schema is `schemas/agnostic-app-project/v1/project.schema.json`. Keep source import, build, package generation, package testing and repository publication as separate gated stages. A package build does not automatically publish to a live repository. Preserve GPL-3.0 obligations and source correspondence for distributed binaries.
