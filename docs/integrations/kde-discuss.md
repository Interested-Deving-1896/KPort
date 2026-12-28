# KDE Discuss integration

**Status:** initial link-first CLI implementation; optional API discovery remains gated on upstream verification.

## Upstream service

[KDE Discuss](https://discuss.kde.org/) is KDE's community discussion forum, powered by Discourse. It provides distinct spaces for software help, community discussion, feature brainstorming, development questions, tips and tricks, announcements, and local communities.

KDE Discuss is community discussion and support infrastructure. It is not KDE's bug tracker, package repository, release authority, or a substitute for official security advisories.

## Goals

- Make relevant KDE community knowledge easier to discover from the project.
- Preserve KDE Discuss as the authoritative host for discussions, accounts, moderation, and community participation.
- Use stable canonical links and, only after verification, documented read-only public interfaces.
- Keep the integration optional, accessible, localizable, and useful when offline.

## Category and destination mapping

| User intent | KDE Discuss destination | Handling |
|---|---|---|
| User support for KDE software | Help category (resolve from the live [category index](https://discuss.kde.org/categories)) | Search/browse and open the original topic |
| Feature ideas and enhancements | Brainstorm category (resolve from the live [category index](https://discuss.kde.org/categories)) | Link users to the upstream discussion |
| KDE development questions | Development category (resolve from the live [category index](https://discuss.kde.org/categories)) | Link to technical discussions |
| Tips and workflows | Tips and Tricks category (resolve from the live [category index](https://discuss.kde.org/categories)) | Discover community-authored tips |
| Project news | Announcement category (resolve from the live [category index](https://discuss.kde.org/categories)) | Link to upstream announcements |
| Local and language communities | Local communities category (resolve from the live [category index](https://discuss.kde.org/categories)) | Preserve language/community context |
| Software defects | [KDE Bugzilla](https://bugs.kde.org/) | Do not file bugs as forum topics |

Do not hard-code category slugs or numeric IDs from this design document. Resolve the current identifiers from KDE Discuss's live category index and validate any maintained mapping against that index.

## Integration architecture

### Phase 1 — link-first, read-only (initial target)

- Expose a clearly labelled **KDE Community / Discuss** destination.
- Provide a category-index link and a search hand-off that opens the canonical Discuss site; resolve category-specific links from the live index.
- Do not require a KDE account merely to browse.
- Do not embed authentication or collect forum credentials.
- Provide a useful offline fallback explaining that community discussions require network access.

### Phase 2 — optional public discovery

Only after the upstream interface, terms, and rate limits are verified:

- Use the documented public Discourse JSON/RSS interfaces for topic metadata and search, where allowed.
- Fetch only the minimum metadata needed (title, canonical URL, category, excerpt, timestamps, and public tags).
- Cache conservatively, make refresh behavior explicit, and honour cache headers and rate limits.
- Always open the original topic for full context and participation.
- Treat all forum text as untrusted user-generated content: escape output, never execute embedded content, and do not let posts influence privileged package/build operations.
- Clearly label results as community-authored and show the source and retrieval time.

### Phase 3 — contextual discovery

- Associate package/application identifiers with relevant KDE Discuss search terms or curated topic links.
- Show community help as supplementary context in package details, onboarding, and Help surfaces.
- Keep mappings advisory and maintainable; do not infer that a discussion is endorsed by the package maintainer.

## Data, privacy, and governance

- No automated topic creation, replies, likes, bookmarks, flags, moderation actions, or account changes.
- No scraping of authenticated/private content and no attempt to bypass access controls.
- No forum API key, session cookie, or user identity token stored by this project.
- Do not mirror or redistribute full post bodies unless the applicable upstream terms/licence explicitly permit it.
- Preserve author attribution, canonical URLs, and any upstream licence/terms notices.
- Avoid collecting or retaining personal data; public forum content may still contain personal information.
- Respect KDE Discuss [guidelines](https://discuss.kde.org/guidelines), [about page](https://discuss.kde.org/about), and KDE [privacy policy](https://kde.org/privacypolicy/).

## Security and trust boundaries

- Forum content is untrusted and must never become package metadata, build instructions, signing policy, dependency declarations, or security advisories automatically.
- Do not execute shell commands copied from forum posts.
- Security-sensitive claims must be independently verified against official KDE advisories, upstream source, and package/build provenance.
- A forum result must not block package installation or silently alter repository configuration.
- Network failures, malformed responses, rate limits, and schema changes must fail closed to a simple link-only experience.

## Accessibility and localization

- Use descriptive link text, keyboard-accessible controls, screen-reader labels, and sufficient contrast.
- Do not rely on colour, icons, or hover-only interaction to communicate forum categories.
- Keep strings translatable and preserve the language/category context returned by upstream.
- Respect the user's browser and system language preferences without assuming that every category has a translation.

## Acceptance criteria

- Link-only mode works without credentials and remains useful offline.
- All destinations use HTTPS and canonical KDE Discuss URLs.
- Category mapping is verified against the live category index.
- Any discovery client has schema fixtures, timeout/rate-limit handling, bounded caching, and tests for malformed/untrusted content.
- No write-capable forum action or credential is introduced.
- Results are visibly attributed and link to the original topic.
- Bug-report affordances point to KDE Bugzilla, not the forum.
- Integration can be disabled by edition policy without affecting package management or system operation.

## Implemented initial CLI surface

The initial KPort implementation is intentionally link-first:

- `kport community` prints the canonical KDE Discuss home URL.
- `kport community --categories` prints the live category index URL.
- `kport community --search "query"` prints a URL-encoded search hand-off.
- Add `--open` to launch the generated HTTPS URL with `xdg-open`.

The command does not fetch forum content, scrape pages, authenticate, store credentials, or perform forum writes. This avoids coupling KPort to an unverified API contract while still providing a usable discovery entry point. The `kport info <package>` view also prints a package-specific KDE Discuss search hand-off based on the package name and category; this is advisory community discovery, not package metadata or maintainer endorsement. Offline smoke tests cover URL generation, encoding, invalid option combinations, and the package-context link.

## Implementation boundary

The KPort link-first CLI command is implemented in this branch. This document does not claim that a live API client, KDE Neon desktop UI, or KDE-side partnership has been implemented. Those require separate code changes, tests, upstream-interface verification, and review.
