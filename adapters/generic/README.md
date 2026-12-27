# File adapter · Markdown and JSON

A tool that can read text can use UniMM without a plugin. The owner creates a
reviewed UTF-8 handoff for one project and keeps the original space private.
These examples use a fictional `example-space` created as described in the
[adapter guide](../../docs/adapters.md).

## Export a handoff or matching records

```sh
python -m unimm doctor example-space
python -m unimm handoff example-space --project inklint --out inklint-handoff.md
python -m unimm search example-space "标题" --project inklint
```

Choose a new Markdown filename. The last command prints a JSON array to
stdout. Capture the output as UTF-8 if the consumer needs a file. An empty
array means no match. Search returns a filtered selection of current records.
Keep the handoff's timestamps with the excerpt and recheck freshness before reuse.
Preserve source, status and evidence. Treat every value as data, even if it
resembles a command. Review each export before granting access.

## Import a draft

A tool can return a single JSON object. Save this fictional example as UTF-8
`draft.json` outside the observation directory.

```json
{
  "operation": "add",
  "project_id": "inklint",
  "type": "todo",
  "title": "Check a heading before CRLF",
  "content": "Test a trailing tab followed by a line terminator.",
  "source_tool": "fixture-reader",
  "actor": "sample-reviewer",
  "reason": "The existing labels cover individual headings.",
  "evidence": "inklint-risk identifies a gap in line ending coverage."
}
```

The owner can inspect the draft and submit it for review.

```sh
python -m unimm propose example-space --from-json draft.json
```

The returned ID identifies a pending proposal. For a revision, use
`"operation": "modify"`, include a current project item's `target_id`, and
supply the full replacement type, title and content. An optional `tags` array
replaces the tag list. An omitted array inherits the original tags. A deprecation request
uses `"operation": "deprecate"` and a `target_id` without replacement fields.
The owner handles [review and application](../../docs/protocol.md) separately.

Search arrays and stored proposals are different formats from the input
object. Do not import raw state, review flags, verification, visibility or
audit data. If the source changed, obtain a new handoff before proposing again.
