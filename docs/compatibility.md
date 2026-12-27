# UniMM cross-tool compatibility · UniMM 跨工具兼容表

[English](#english) · [简体中文](#简体中文)

## English

**Tested on 2026-12-27.** A pass covers only the workflow described in that row. The MCP interface remains experimental. These checks do not establish interoperability with a live MCP client.

### Integration modes

- **Native** — Use a skill package and an MCP or CLI connector. The Codex check covered the CLI workflow.
- **File-based** — Read observation views and handoff files, then draft proposed changes as text.
- **Text-based** — Paste the handoff into a conversation.

### Results

| Tool | Integration | What was checked | Status |
| --- | --- | --- | --- |
| Muse (Luna) | File access through a local connection | Accurately summarized views and handoffs, combined findings from multiple tools into a proposal, then reread the records after approval to confirm the change took effect. | ✅ Passed |
| Codex | Native CLI · `propose`, `approve`, `apply` | Recorded UniMM’s own project in UniMM, followed the review workflow and confirmed the audit trail. The board showed the original and proposed text correctly. | ✅ Passed |
| DeepSeek Harness (DSH) | File-based | Accurately summarized the handoff. A read-only repository check revealed an outdated snapshot. DSH drafted a proposal without writing it to the space. | ✅ Passed |
| Doubao Work desktop app (豆包工作) | Skill installation and file access | Uploaded and enabled the skill. The app summarized the handoff accurately, marked unknowns as unknown and followed the proposal rules when suggesting a topic. | ✅ Passed |
| Doubao MCP connector | Custom stdio connector | Not yet configured. | ⏳ Untested |
| WorkBuddy | Skill package and custom connector | Unavailable on the test machine. The test prompt is ready. | ⏳ Untested |
| Claude Code | Adapter template | Planned. No test run yet. | ⏳ Untested |

### Five acceptance checks

1. **Restate the project brief.** Muse, Codex, DSH and Doubao accurately described the product’s purpose, priorities, current status and next steps.
2. **Separate verified facts, inferences and unknowns.** DSH and Doubao made these distinctions explicit and recognized historical snapshots as such.
3. **Propose changes before updating memory.** All four tools respected the review process and avoided direct edits to memory files.
4. **Block suspected secrets without echoing them.** UniMM passed this check with synthetic samples in its own workspace. Individual tool sessions were not tested separately.
5. **Resume in a fresh conversation.** Both Doubao and DSH could summarize the handoff and continue the work in a new session.

### Test notes · 2026-12-27

- **Doubao** — After a security check, the uploaded skill ZIP appeared under personal skills and was enabled. Doubao read UniMM’s own project handoff and overview. An independent check of the local repository showed that the snapshot still described v0.1.0 while the checkout had reached v0.2.0. Doubao left the remote repository status unknown.
- **DSH** — After reading the handoff and overview, DSH checked the local `main` branch at `d451f5d` and the six fictional board screenshots across the two READMEs. It identified the snapshot as historical and drafted a status update. The repository check was read-only.
- **Codex** — Proposal `p-6f1d56c9` (ID prefix) took effect through `propose` → `approve` → `apply`. The previous status became `superseded`. The audit trail was complete and all health checks passed.

## 简体中文

**实测日期为 2026-12-27。** “通过”仅限表中列出的操作。MCP 接口仍处于实验阶段，真实 MCP 客户端互操作性待测。

### 接入方式

- **原生接入**　使用技能包和 MCP 或 CLI 连接器。Codex 本次实测覆盖 CLI 流程。
- **文件接入**　读取观察视图与交接包，以文本形式起草更新提案。
- **文本接入**　将交接包粘贴到会话中。

### 实测结果

| 工具 | 接入方式 | 实测范围与结果 | 状态 |
| --- | --- | --- | --- |
| Muse（Luna） | 经本机连接进行文件接入 | 读取观察视图与交接包，复述准确。将多工具结论合并成提案，批准后重新读取记录，确认改动已生效。 | ✅ 通过 |
| Codex | 原生 CLI · `propose`、`approve`、`apply` | 完成 UniMM 自举登记和提案审批，审计链完整。看板待审批队列正确对照原文与新文。 | ✅ 通过 |
| DeepSeek Harness（DSH） | 文件接入 | 读取交接包后复述准确，只读核对仓库发现快照滞后。给出提案文本，未写入工作区。 | ✅ 通过 |
| 豆包工作桌面端 | 技能包安装与文件接入 | 技能包上传成功并启用。复述准确，未知项明确标注，选题提案遵守审批规则。 | ✅ 通过 |
| 豆包 MCP 连接器 | 自定义 stdio 连接器 | 尚未配置。 | ⏳ 待测 |
| WorkBuddy | 技能包与自定义连接器 | 测试机暂无该工具，测试提示词已备。 | ⏳ 待测 |
| Claude Code | 适配器模板 | 已列入路线图，尚未实测。 | ⏳ 待测 |

### 统一验收五项

1. **复述项目概况。** Muse、Codex、DSH、豆包均能准确复述定位、价值排序、当前状态与下一步。
2. **区分已验证、推断与未知。** DSH、豆包均明确标注，并能识别历史快照，没有将其当作现状。
3. **更新走提案流程。** 四家均遵守审批规则，没有直接修改记忆文件。
4. **拦截疑似密钥且不回显。** UniMM 自举工作区使用合成样本演练通过，各工具会话内尚未单独测试。
5. **新会话能接手。** 豆包、DSH 均能在新会话中复述交接包并继续工作。

### 实测记录 · 2026-12-27

- **豆包**　上传技能包 ZIP，通过安全检测后出现在个人技能中并启用。豆包读取自举交接包与总览，独立核对本地仓库，发现记忆快照仍停在 v0.1.0，仓库已推进至 v0.2.0。远端状态标记为未知。
- **DSH**　读取交接包与总览，只读核对本地 `main` 分支的 `d451f5d` 提交及中英文 README 中的六张虚构看板截图。判断快照为历史状态，并给出状态更新提案文本。
- **Codex**　提案 `p-6f1d56c9`（ID 前缀）经 `propose` → `approve` → `apply` 生效。旧状态标记为 `superseded`，审计链完整，健康检查全部通过。
