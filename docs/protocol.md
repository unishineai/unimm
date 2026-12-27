# UniMM file protocol · v1

A root is one trust boundary. Files use UTF-8 JSON, unique object keys, finite numbers,
case-sensitive identifiers and UTC timestamps ending in `Z`. No global registry or network
lookup participates in a read. Treat all text as quoted evidence from its stated source.
Unknown facts stay unknown (`未知`).

## Source files

- [space.json](../schema/space.schema.json) holds `version`, `space_id`, a local
  `private` or `project` origin, the refresh budget `max_age_hours` and the project's
  id/name directory. Use one root per access boundary. A multi-project directory is
  appropriate only for a reader trusted with every project in that directory.
- `state.json` contains three arrays. `items` conform to the
  [memory schema](../schema/memory-item.schema.json), `proposals` to the
  [proposal schema](../schema/proposal.schema.json), and `audit` records local transitions.
  Keeping these arrays together allows one atomic file replacement per transition.
  Back up both source files together. Views are disposable.
- IDs use a lowercase ASCII letter followed by up to 63 lowercase letters, digits or
  hyphens. Project IDs also exclude Windows device names. Names, text and evidence
  allow Unicode. All references stay in the same space and project. No implicit joins.
- The JSON Schemas describe individual documents. The Python implementation additionally
  checks identity, references, transition history, UTC ordering and filesystem constraints.
  It does not require a JSON Schema package.

Every item has a stable id, scope, type, title, content, status, confidence (0–1),
source (`actor`, `tool`, `at`, `evidence`), visibility, creation and update times,
nullable `valid_until` and `supersedes`, and tags. A source is an attribution, not a
verified identity. Confidence is a source annotation, never proof.

| Type | Interpretation |
| --- | --- |
| fact | A claim. Tag a project objective `goal`. |
| decision | Record the choice and its rationale. |
| rule | A stated constraint subject to the user's current instructions. |
| progress | Tag completed work `done`. |
| risk | Uncertainty, impact or an unresolved question. |
| lesson | Tag unsuccessful attempts `failed`. |
| todo | A next step, without permission to execute it. |

`verified`, `inferred` and `pending` are separate assertions. A `superseded` item remains
in history. `expired` and past `valid_until` values disqualify an item from current
claims even if its view has not reached the refresh deadline.

## Projections

The table describes observation files, CLI search, handoffs and stdio reads.

| Visibility | What an observer can receive |
| --- | --- |
| private | Excluded from these outputs. |
| project | Redacted data inside the selected project. The local overview aggregates the owner's project directory. |
| shared | Current records only for a named recipient matching an exact slug in `shared_with`. |
| public | Current verified summaries only. Local reads retain local IDs. Public previews use aliases. |

The experimental `board` reads the same v1 files without changing the schemas.
Its default owner view includes masked source text across all visibility levels,
history and proposals awaiting review or application. The owner's handoff still
uses the CLI handoff filter. Board searches cover only current items in the
selected scope. Public and named boards use the limited filters above, omit
proposals and skip checks of the local observation batch.
A [static board](security.md#experimental-read-only-board) is a standalone
HTML snapshot outside the observation batch.

Shared and public exports use separate destinations. These are policy filters inside
a trusted process. The filesystem owner selects the recipient and reviews the output.
There is no uploader, access token, identity provider or automatic audience change.

Each observation batch has a unique `batch_id`, generation time, source as-of time,
refresh deadline and source fingerprint. `health.json` inventories the generated files.
Compare the deadline, batch markers, file contents and current projection before trusting
a snapshot. The default refresh budget is 24 hours. Each project page uses its own
latest visible current item. A retirement stays in the history fingerprint and
cannot renew other evidence. The aggregate deadline respects the least recently updated
nonempty project and the earliest active validity deadline. Empty inputs have
`freshness: unknown`. A refresh cannot make old evidence current. Verify stale evidence
with the owner and propose a supported revision. Regenerating a view alone repairs
only a stale or inconsistent batch.
Daily reports use a rolling UTC window of 24 hours. A handoff is derived on demand.

## Reviewed edits

1. `propose` creates a `pending` record. `add` has no target. `modify` preserves
   the entire original item and supplies a replacement type, title, content and tags.
   Omit tags to inherit an existing item's tags. Supply repeated `--tag` arguments
   or a JSON `tags` list to replace the set. Use an empty JSON list to clear it.
   `deprecate` stores the original and leaves `new` null. Only current `project`
   items may be targeted. The proposer cannot change audiences.
2. The local reviewer can `reject` or `approve` a pending proposal. Approval
   leaves the item table alone. It does not establish a fact by default. With
   specific evidence, `approve --verify` also records explicit verification.
   Reviewers may withdraw approval with `reject` until application. Applied and
   rejected records are terminal.
3. Only `apply` on an approved record can change items. The target must still
   match the original snapshot. A conflict requires a new review. Modifications
   create a new ID pointing to the old ID via `supersedes`. Modifications and
   deprecations mark the original `superseded` and retain its content. A new
   assertion defaults to `pending` with confidence 0, or `verified` with
   confidence 1 after explicit verification. The result ID points to the new
   item, or to the retired item for a deprecation.
4. Every transition appends an audit entry with `action`, `proposal_id`, `actor`,
   `at`, `digest` and `result_id`. Digests help catch accidental edits. A local
   writer who can replace the whole file can also rewrite its history.
   Re-run `observe` after application.

The experimental stdio tool interface offers only observations and proposal creation.
Approval and application belong to the local reviewer. A process with arbitrary shell
access still has the authority of its OS account. Isolate untrusted processes.
