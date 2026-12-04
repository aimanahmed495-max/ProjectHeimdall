# Changelog

All notable changes to Project Heimdall. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Each entry is the title of a merged pull request, with its number. Release dates are the GitHub release dates (UTC). Dependabot pull requests that were closed without merging are not listed.

## [Unreleased]

No changes merged since v0.9.0-beta.

## [v0.9.0-beta] - 2026-11-06

Prototype 3: feature-complete beta.

### Added
- feat(osint): structured JSON logging for pipeline events (T06) (#74)
- feat: add demo reset and preflight script (T14) (#75)
- feat: normalize OSINT object classes for corroboration (#78)
- feat(vision): trigger-driven activation (T16, Closes #34) (#94)
- feat(osint): Bluesky getAuthorFeed watchlist adapter (T15) (#95)
- feat(backend): login rate limiting (T17) (#98)

### Changed
- test: add frontend browser end-to-end coverage (#56)
- ci: run frontend browser tests in pull requests (#57)
- Chore/agent workflow (#59)
- docs: OSINT pipeline doc (T09) (#73)
- test(e2e): OSINT pipeline E2E with two matching sources (T02) (#76)
- docs: plan for T15 Bluesky source adapter (#77)
- docs: plan login rate limiting (T17) (#79)
- docs: T16 plan for vision trigger-driven activation (#80)
- docs(ai-log): draft entries for the first Cursor agent batch (#81)
- docs: plan CI job for OSINT pipeline E2E (T04) (#82)
- test(e2e): OSINT pipeline negative and failure cases (T03) (#83)
- docs: refresh OSINT READMEs for live path (T13) (#87)
- docs: OSINT QA log draft (T12) (#88)
- docs: refresh OSINT pipeline doc for T01/T06/unknown (T09) (#89)
- docs(osint): Google-style docstrings for ai-brain public APIs (T11) (#90)
- docs: refresh OWASP audit for live OSINT path (T08) (#91)
- Update CI workflow to use Ubuntu 24.04 (#92)
- ci: add e2e-pipeline job for OSINT pipeline E2E (T04) (#93)
- Update Playwright installation command (#96)
- test(e2e): cover frontend event history filters (#99)
- docs: mark T04 and T14 done in task queue (#101)
- Update AI usage log with recent OSINT tasks and changes (#103)

### Fixed
- fix(osint): never corroborate on unknown class (#84)
- fix(frontend): align threat-status filters with backend (#86)

## [v0.5.0-alpha] - 2026-10-09

Prototype 2: midterm alpha.

### Added
- feat: connect five-table database relationships (#18)
- feat: integrate camera state updates with vision (#20)
- feat: add secure authentication foundation (#22)
- feat: add frontend authentication flow (#23)
- feat: protect API writes and authenticate vision (#24)
- feat: normalize threat origins and authenticate OSINT (#25)
- feat: connect original dashboard to core backend (#26)
- feat: add authenticated CRUD and soft deletion (#29)
- feat: integrate dashboard actions with the real backend (#30)
- feat(osint): add live source adapters, keyword filter, and corroboration (#50)

### Changed
- chore(ci): add complexity caps, dependency scanning, and vision job (#38)
- docs: add OWASP audit, architecture diagrams, and developer setup guide (#49)
- docs: add Prototype 2 AI usage entries and Team Lead certification (#51)

## [v0.1.0-alpha] - 2026-09-11

Prototype 1: foundation and data layer.

### Added
- feat: align database schema with final report (#3)
- feat: add five-module API skeleton and Docker setup (#4)
- feat(frontend): add dashboard prototype (#5)
- feat: add YOLOv8 vision pipeline against Heimdall API (#6)
- feat: add OSINT ingestion agent with Groq classification (#7)
- feat: add synthetic database seeder (#9)

### Changed
- chore: add CI pipeline with lint, tests, and secret scanning (#8)
- docs: consolidate AI usage logs into a single file (#10)
- docs: write comprehensive root README with setup and architecture (#16)
- chore: wire frontend service into docker-compose (#17)

[Unreleased]: https://github.com/aimanahmed495-max/ProjectHeimdall/compare/v0.9.0-beta...HEAD
[v0.9.0-beta]: https://github.com/aimanahmed495-max/ProjectHeimdall/compare/v0.5.0-alpha...v0.9.0-beta
[v0.5.0-alpha]: https://github.com/aimanahmed495-max/ProjectHeimdall/compare/v0.1.0-alpha...v0.5.0-alpha
[v0.1.0-alpha]: https://github.com/aimanahmed495-max/ProjectHeimdall/releases/tag/v0.1.0-alpha
