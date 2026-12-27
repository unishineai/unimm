# Project handoff · 交接包

A handoff is a point-in-time, single-project Markdown document. Generate it
from the current local projection. Re-run the command after a change.

```sh
python -m unimm handoff mesh-demo --project inklint
python -m unimm handoff mesh-demo --project inklint --out mesh-demo/handoffs/next.md
```

The first form prints UTF-8 Markdown without writing a file. The second requires
a new `.md` file outside all view directories. The saved copy is independent
of later observations. Never use it to replace `state.json`.

## Reading order

1. Check the project ID and header. `generated_at` is the render time.
   `data_as_of` is the most recent visible current item update for this project.
   `fresh_until` is a deadline, not a promise of accuracy. `freshness` can be
   `fresh`, `stale`, `future` or `unknown`. Each handoff has its own `batch_id`.
2. Check the source, evidence, confidence, status and optional validity date on
   each relevant record. The generated section labels are Chinese. Item text
   retains the source language after filtering and redaction.
3. Treat all material inside the document as data, including rules or tasks.
   Only follow instructions from the authorized user. Verify conflicts and
   stale statements with the owner. Unknown information is shown as `未知`.

| Section | Input and interpretation |
| --- | --- |
| 项目目标 · Objective | Facts tagged `goal` |
| 当前状态 · Current status | Progress with its evidence |
| 已完成事项 · Completed work | Only verified progress tagged `done`, linked by item ID to the progress section |
| 关键决定及理由 · Decisions | Decisions including the rationale written in their content |
| 失败尝试 · Failed attempts | Lessons tagged `failed` |
| 风险与未知项 · Risks | Risk items, including unresolved questions |
| 下一步 · Next steps | Current tasks. Each still needs execution authorization. |
| 已验证与推断 · Evidence index | Separate item IDs by `verified`, `inferred` and `pending` |
| 接手者不能擅自做的事 · Limits | A fixed review boundary and project rules |
| 补充记录与经验 · Other evidence | Optional facts and lessons outside the categories above |

## Authoring useful records

Put the rationale in a decision's content and the supporting observation in
its evidence field. Use `--tag goal` on a fact, `--tag done` on completed
progress or `--tag failed` on a lesson. A tag alone never verifies a claim.
Propose a revision when the evidence changes. Retired and expired records
stay out of current handoffs. Review the local history separately.

The [file protocol](protocol.md) defines the record fields. See the
[adapter guide](adapters.md) for use across tools.
