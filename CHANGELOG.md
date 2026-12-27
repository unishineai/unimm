# Changelog

## [0.2.0](https://github.com/unishineai/unimm/releases/tag/v0.2.0) · 2026-12-27

- Added an experimental, read-only `board` with Chinese and English controls.
  Open it on `127.0.0.1` or save a single offline HTML file.
- The default board includes private records and proposals for the owner.
  Use `--public` or `--audience` for a limited preview and review the contents
  before sharing. Existing handoff filters and v1 file schemas are unchanged.

## [0.1.0](https://github.com/unishineai/unimm/releases/tag/v0.1.0) · 2026-12-27

First source release of UniMM · Unified Memory Mesh, a local-first protocol
for sharing reviewed project context across AI tools.

- Defined file schemas for spaces, memory items and proposals.
- Added local initialization, fictional demo data, UTF-8 Markdown observations,
  per-project handoffs, deterministic search and batch diagnostics.
- Added audience filters, explicit public previews, a redaction report and a
  pre-write scanner for common credential patterns.
- Added reviewed additions, revisions and retirements with retained history
  and an audit event for each transition.
- Added the experimental six-tool stdio interface and manual workflows for
  Codex, DeepSeek Harness, Muse and file-based clients.
- Added English and Simplified Chinese walkthroughs, a runnable fictional
  heading check and tests on Windows and Ubuntu with Python 3.11 and 3.14.

This release includes source code only. Run it from the extracted source
directory with Python 3.11 or later. No third-party runtime packages are required.
