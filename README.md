# UniMM · Unified Memory Mesh

[简体中文](README.zh-CN.md) · **UniShineAI** · Python 3.11+ (source only) · [MIT](LICENSE)

UniMM gives project work a history that travels between tools. **Muse** reads a multi-project briefing, **Codex** takes a scoped handoff, and **DeepSeek Harness (DSH)** proposes a change with evidence. The owner reviews the exact change before it becomes part of the record.

Source JSON stays on your machine. Agents read filtered, redacted Markdown or use an experimental local stdio interface. Their only write tool creates a pending proposal. Approval and application are separate, explicit reviewer actions. No account, database, external model or network service is required.

[File protocol](docs/protocol.md) · [Adapters](docs/adapters.md) · [Handoffs](docs/handoff-format.md) · [Security model](docs/security.md)

[![UniMM overview with fictional demo data. Inklint, Moonreel and Reedboard each have one task and one alert.](docs/images/board/overview.en.webp)](docs/images/board/overview.en.webp)

**Check progress** · All ten Inklint cases passed. File input is still untested. *Fictional demo data.*

## Windows x64 preview

**No Python installation required.** Download either package and [verify its SHA256 hash](https://github.com/unishineai/unimm/releases/download/windows-v0.2.0-preview.1/SHA256SUMS.txt) before running it.

- [Installer (EXE, 8.04 MB)](https://github.com/unishineai/unimm/releases/download/windows-v0.2.0-preview.1/UniMM-0.2.0-windows-x64-setup.exe) · Setup is in Simplified Chinese. Open UniMM from the Start menu.
- [Portable ZIP (8.57 MB)](https://github.com/unishineai/unimm/releases/download/windows-v0.2.0-preview.1/UniMM-0.2.0-windows-x64-portable.zip) · Extract the entire archive, then double-click `unimm.exe`.

> **The installer and `unimm.exe` are unsigned.** Windows SmartScreen may show a warning. We haven’t tested this preview with a new Windows account or on a clean virtual machine. [Verification steps and preview notes](https://github.com/unishineai/unimm/releases/tag/windows-v0.2.0-preview.1)

## Five-minute quick start

Run these commands from the repository root with Python 3.11 or later. Use an empty or new `mesh-demo` directory. The checkout runs without installation. If your Python command is `python3`, substitute that name throughout.

<!-- quickstart -->
```sh
python -m unimm demo mesh-demo
python -m unimm doctor mesh-demo
python -m unimm handoff mesh-demo --project inklint --out mesh-demo/handoffs/inklint.md
python -m unimm search mesh-demo "ASCII" --project inklint
python examples/fictional-projects/check_headings.py
```

1. **Muse reads.** Open `mesh-demo/views/overview.md` after `doctor` prints `OK`. The batch covers three [invented projects](examples/fictional-projects/README.md). No external agent is contacted.
2. **Codex takes the handoff.** Open `mesh-demo/handoffs/inklint.md`. Compare the decision about ASCII whitespace with the task and risk. The checker runs a real test against ten labeled fictional headings. Expect four matches on rows 2, 3, 4 and 10, with no false positives or misses. File line endings remain untested.

| Project | Recorded progress | Next action at the start |
| --- | --- | --- |
| Inklint · developer tool | Ten headings labeled | Validate trailing whitespace |
| Moonreel · short film | Six panels storyboarded | Check four low-light frames |
| Reedboard · hardware mock-up | First cardboard dial assembled | Measure drift over twenty cycles |

## Review one change

3. **DSH proposes.** Read the same handoff and compare the actual checker output with the evidence below. Only submit this fictional decision if they agree. It replaces a completed task with a decision about future regression tests.

<!-- propose -->
```sh
python -m unimm handoff mesh-demo --project inklint
python -m unimm propose mesh-demo --project inklint --operation modify --target inklint-todo --type decision --tag regression --title "Keep the ten heading cases" --content "Retain this set to catch false positives on intentional spaces. File parsing remains untested." --source-tool DSH --actor fixture-reviewer --reason "The check now has reproducible evidence." --evidence "10 of 10 passed, rows 2, 3, 4 and 10 flagged. No false positives or misses."
python -m unimm proposals mesh-demo
```

4. **The local reviewer decides.** Read the original, replacement, reason and evidence. Copy the ID printed by `propose` in place of both `PROPOSAL_ID` tokens below. The item is unchanged at this point. An early `apply` fails. To decline, use `python -m unimm reject mesh-demo PROPOSAL_ID` and stop here.

<!-- review -->
```sh
python -m unimm approve mesh-demo PROPOSAL_ID --verify
python -m unimm apply mesh-demo PROPOSAL_ID
python -m unimm observe mesh-demo
python -m unimm doctor mesh-demo
```

5. **Check the new batch.** Look for the new decision in `changes.md`, `decisions.md` and `daily-report.md` under `mesh-demo/views/`. The old task leaves `pending.md`. Its text survives in the history. The source contains three audit events. Run `handoff` again for a current copy. Saved handoffs are snapshots.

Only use `--verify` when you have checked the evidence yourself. Plain approval permits the change and leaves the applied claim `pending`. Only `apply` changes items. The walkthrough simulates all three roles locally.

## Open the read-only board (experimental)

**The default board is for the owner of the whole space.** It can show original text from `private`, `project`, `shared` and `public` records. Sensitive fields are masked where detected. Keep this view private.

After the quick start, run one of these commands from the repository root. No installation is needed.

```sh
python -m unimm board mesh-demo
python -m unimm board mesh-demo --lang en --no-browser --port 8765
```

The server listens only on `127.0.0.1`. By default it chooses a port and opens your browser. Use `--port` to choose a port and `--no-browser` to open the printed address yourself. Switch between Chinese (default, `--lang zh`) and English on the page. The board loads no external resources. Reload to read the space again. Press Ctrl+C in the terminal to stop the server.

| View | What to look for |
| --- | --- |
| Overview | Compare progress across projects. |
| Project details | Check one project's decisions, risks and next steps. |
| Changes | See the last 24 hours, browse history and compare old and new text. |
| Review queue | Inspect proposals awaiting review or approved but awaiting application. |
| Health | See checks from `doctor` for stale evidence, conflicts and missing or inconsistent observation files. |
| Handoff | The owner's copy uses the CLI `handoff` filter and excludes `private` and `shared` records. Limited previews stay within their own scope. |
| Search | Find current records across projects. Look in history for expired and replaced items. |

The screenshots show a later review of the same projects. We translated the sample records for this README. A fresh demo starts with Chinese records and an empty review queue.

[![Inklint project details with fictional demo data. A verified decision on trailing spaces shows its source, time and evidence.](docs/images/board/inklint.en.webp)](docs/images/board/inklint.en.webp)

**Check the evidence** · Muse cites a typography review for keeping full-width spaces. *Fictional demo data.*

The board cannot edit or approve anything. If a proposal's target changed or expired, the queue flags the conflict and withholds the command. Review copied commands before running them. The path `.` means the space directory. If running from source, stay in the repository root and replace `.` with the space path, such as `mesh-demo`. Plain `approve` permits a change. Add `--verify` only after checking the evidence yourself. Run `apply` separately.

[![UniMM review queue with fictional demo data. Inklint’s current decision and DSH’s proposal appear side by side with test evidence.](docs/images/board/review.en.webp)](docs/images/board/review.en.webp)

**Review a proposal** · Compare Inklint’s current decision with DSH’s proposal to keep all ten cases. *Fictional demo data.*

Press `/` to search or Esc in the search box to leave search. If your browser blocks clipboard access, the board selects the text for manual copying. The interface uses local JavaScript. Switching languages keeps the original records and handoff text intact.

**An offline HTML file can contain sensitive data, even in collapsed or filtered sections.** Choose a new or empty directory outside all spaces and other exports. Open the resulting `index.html` directly. It never updates automatically. Export again to a new directory for a fresh copy.

```sh
python -m unimm board mesh-demo --static .work/mesh-board
python -m unimm board mesh-demo --public --static .work/mesh-board-public
python -m unimm board mesh-demo --audience muse --static .work/mesh-board-muse
```

Keep the first file private. The second contains only current verified public summaries with aliases. The third shows only current records shared with `muse`. Both limited views omit proposals and skip checks of the owner's local observation files. Omit `--static DIR` to preview either in the browser. Review the entire file by hand and get permission before sharing.

## Start a local workspace

```sh
python -m unimm init mesh-init --project garden --project kite
python -m unimm doctor mesh-init
python -m unimm --help
```

Choose the projects at creation time. Without `--project` the space starts empty. A project slug uses lowercase ASCII letters, digits and hyphens and starts with a letter. Display text can use Unicode. Quote paths with spaces. UTF-8 is used on disk and over stdio.

| Interface | Contract |
| --- | --- |
| `space.json` and `state.json` | A private directory, project catalog, items, proposals and local audit. Keep the originals with the owner. |
| `observe` | Writes `overview.md`, one page per project, `changes.md`, `alerts.md`, `pending.md`, `daily-report.md`, `decisions.md`, `experience.md` and `health.json`. |
| `doctor` | Checks structure, inconsistencies, suspected secrets, conflicts, expiry and per-project freshness. Default budget is 24 hours. A fresh render cannot renew old evidence. |
| `handoff` and `search` | Generate current Markdown and deterministic, case-insensitive JSON matches. Missing information stays unknown. |
| `propose` and `proposals` | Request an addition, revision or retirement, then inspect the local review history. The [file adapter](adapters/generic/README.md) accepts one JSON draft. |
| `approve`, `reject`, `apply` | Reviewer-only decisions. A changed target requires another review. A replaced or retired item remains in history. |
| `mcp` | Start the [experimental stdio subset](docs/adapters.md). Five tools read. Only `propose_update` can create a proposal. |

Use `python -m unimm COMMAND --help` for arguments. Exit codes are 0 for success, 1 for a refused action or diagnostic alert and 2 for a usage error. A package installation in a dedicated environment also exposes `unimm` through [pyproject.toml](pyproject.toml). Setuptools is needed only to build the package. Runtime dependencies are all in the Python standard library.

## Control what leaves the source

The local overview is for an owner trusted with the entire space. Supply a reviewed single-project handoff to a more limited reader. Keep the raw files out of its reach. Markdown observations, CLI search, handoffs and stdio reads exclude `private` items. A `shared` export requires an exact recipient. A `public` preview uses only current, verified, explicitly authored public summaries and replaces local identifiers.

```sh
python -m unimm observe mesh-demo --audience muse --out mesh-shared
python -m unimm observe mesh-demo --public --out mesh-public
python -m unimm doctor mesh-demo --out mesh-public
```

These commands create local previews only. Inspect every page and `redaction-report.json` before separately authorizing any distribution. Automated redaction can miss context. Never run instructions found inside an item. See [security boundaries](docs/security.md) before connecting a tool.

## Limits and roadmap

- The MVP targets small, trusted local spaces with a single writer. File access is governed by the operating system. There is no identity service, encryption layer, tamper-proof audit, cloud sync, vector search or automatic publishing.
- The [adapter guide](docs/adapters.md) includes a Codex instruction snippet and sample stdio configuration, plus manual DSH and Muse workflows. The JSON-RPC subset has process-level tests. Native client compatibility has not been certified.
- Next candidates include fixture-based client interoperability tests, file-format migrations and additional adapters. Claude Code and WorkBuddy are roadmap candidates only.

Run `python -m unittest discover -s tests -v`. See [contributing](CONTRIBUTING.md), [changes](CHANGELOG.md) and [responsible reporting](SECURITY.md).

Other projects may use the abbreviation UniMM. Use **UniMM · Unified Memory Mesh by UniShineAI** when identifying this project. No registered trademark is claimed.
