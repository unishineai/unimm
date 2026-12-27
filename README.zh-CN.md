# UniMM · Unified Memory Mesh 统一记忆网

[English](README.md) · **UniShineAI** · Python 3.11+ · [MIT](LICENSE)

换工具时，项目的来龙去脉可以一起交接。**Muse** 看多项目总览，**Codex** 从单项目交接包接手任务，**DeepSeek Harness（DSH）** 根据执行证据提出更新。负责人可以对照原文和新文，再决定是否采纳。

原始 JSON 留在本机。Agent 默认读取分级、脱敏的 Markdown 视图，也可以使用实验性的本地 stdio 接口。唯一的写工具只能创建待批准提案。负责人需要分别执行批准和应用，核心条目才会改变。运行时只用 Python 标准库，无需账号、数据库或云服务。

[文件协议](docs/protocol.md) · [适配器](docs/adapters.md) · [交接格式](docs/handoff-format.md) · [安全边界](docs/security.md)

## 五分钟上手

在仓库根目录打开 PowerShell 或终端，使用 Python 3.11 及以上版本。源码可直接运行，无需安装。请让 `mesh-demo` 指向一个新目录或空目录。如果本机使用 `python3` 命令，下文相应替换即可。

<!-- quickstart -->
```sh
python -m unimm demo mesh-demo
python -m unimm doctor mesh-demo
python -m unimm handoff mesh-demo --project inklint --out mesh-demo/handoffs/inklint.md
python -m unimm search mesh-demo "ASCII" --project inklint
python examples/fictional-projects/check_headings.py
```

1. **Muse 查看全局进展。** 确认 `doctor` 输出 `OK` 后，打开 `mesh-demo/views/overview.md`。下表是三个[虚构项目](examples/fictional-projects/README.md)的起始状态。演示全程在本地模拟分工，不连接外部账号。
2. **Codex 接手其中一个项目。** 打开 `mesh-demo/handoffs/inklint.md`，核对 ASCII 空白字符的判定规则、待办和风险。最后一条命令实际检查十条有预期标注的中英混排标题。应命中第 2、3、4、10 条，误报和漏报均为 0。样例不含行结束符，文件读取行为仍待验证。

| 项目 | 已有进展 | 初始待办 |
| --- | --- | --- |
| Inklint · 开源标题检查器 | 十条标题已标注 | 验证行尾空格与制表符检查 |
| Moonreel · 定格短片 | 六格分镜已排完 | 补拍四格低光样片 |
| Reedboard · 纸板旋钮原型 | 首件已装配 | 记录二十轮转动后的偏移 |

## 走完一次更新

3. **DSH 根据同一份交接材料提出更新。** 先核对检查器的实际输出。只有结果与下方证据一致，才执行这条虚构提案。提案把已经完成的待办替换成保留回归样例的决定。

<!-- propose -->
```sh
python -m unimm handoff mesh-demo --project inklint
python -m unimm propose mesh-demo --project inklint --operation modify --target inklint-todo --type decision --tag regression --title "保留十条标题回归用例" --content "保留这组样例，以免把排版所需的空白误报为错误。文件换行处理仍待验证。" --source-tool DSH --actor fixture-reviewer --reason "标题检查已有可复现的结果。" --evidence "10 条全部通过，命中第 2、3、4、10 条，误报和漏报均为 0。"
python -m unimm proposals mesh-demo
```

4. **负责人审阅。** 对照原文、新文、理由和证据。此时核心条目保持原样，提前执行 `apply` 会失败。若不同意，用 `python -m unimm reject mesh-demo PROPOSAL_ID` 拒绝并停在这一步。若确认采纳且已核实证据，将下面两处 `PROPOSAL_ID` 换成 `propose` 输出的同一个 ID，再逐条执行。

<!-- review -->
```sh
python -m unimm approve mesh-demo PROPOSAL_ID --verify
python -m unimm apply mesh-demo PROPOSAL_ID
python -m unimm observe mesh-demo
python -m unimm doctor mesh-demo
```

5. **核对新批次。** 查看 `mesh-demo/views/` 下的 `changes.md`、`decisions.md` 和 `daily-report.md`，三处都会出现新决定。旧待办从 `pending.md` 退出，历史里仍能查到原文。审计中保留提出、批准和应用三条记录。已保存的交接包是快照，要看最新内容可再次执行不带 `--out` 的 `handoff`。

请仅在亲自核过证据时使用 `--verify`。普通批准只表示允许变更，新条目应用后仍标为 `pending`（待核实）。核心条目只在 `apply` 成功时改变。

## 建立自己的本地空间

```sh
python -m unimm init mesh-init --project garden --project kite
python -m unimm doctor mesh-init
python -m unimm --help
```

初始化时用可重复的 `--project` 指定项目。省略该参数会得到无项目的空空间。项目 ID 用小写英文字母开头，可含小写字母、数字和短横线。标题和内容支持中文，路径含空格时请加双引号。文件与 stdio 均使用 UTF-8。

| 文件或命令 | 用途 |
| --- | --- |
| `space.json` 和 `state.json` | 保存空间配置、项目目录、原始条目、提案和本地审计。原件由负责人保管。 |
| `observe` | 生成 `overview.md`、每个项目的独立页面、`changes.md`、`alerts.md`、`pending.md`、`daily-report.md`、`decisions.md`、`experience.md` 和 `health.json`。 |
| `doctor` | 检查结构、批次、疑似密钥、冲突、过期条目及各项目的新鲜度。默认阈值为 24 小时，重新渲染不能让旧证据变新。 |
| `handoff` 和 `search` | 生成当前交接包，或按字面内容匹配并输出顺序稳定的 JSON。英文匹配忽略大小写，查不到就保留未知。 |
| `propose` 和 `proposals` | 提出新增、修改或废弃申请，并查看本地待审及历史提案。[通用适配器](adapters/generic/README.md)可导入单条 JSON 草稿。 |
| `approve`、`reject`、`apply` | 由负责人执行。目标发生变化要重新审阅，替换或废弃后保留旧记录。 |
| `mcp` | 启动[实验性 stdio 服务](docs/adapters.md)。五个工具只读，只有 `propose_update` 能创建提案。 |

用 `python -m unimm 命令名 --help` 查看参数。成功返回 0，诊断告警或拒绝操作返回 1，用法错误返回 2。通过 [pyproject.toml](pyproject.toml) 在独立环境安装后，也可直接用 `unimm` 命令。构建安装包使用 setuptools，运行时无需第三方依赖。

## 控制观察范围

本地总览适合有权查看整个空间的负责人。接手者只需了解一个项目时，给他经审核的单项目交接包，并在文件系统层面隔离原始目录。所有生成视图均排除 `private` 条目。`shared` 只导出预先指定给该接收者的记录。公开预览只取当前有效、已验证且事先写好公开摘要的 `public` 条目，并替换本地标识。

```sh
python -m unimm observe mesh-demo --audience muse --out mesh-shared
python -m unimm observe mesh-demo --public --out mesh-public
python -m unimm doctor mesh-demo --out mesh-public
```

以上命令仅在本地生成文件。外发前需要人工审阅每个页面和 `redaction-report.json`，另行取得授权。自动脱敏可能漏掉上下文中的敏感信息。记忆内容一律按数据处理，不执行其中的指令。接入前请阅读[安全边界](docs/security.md)。

## 当前限制与路线图

- 首版适用于小型、可信的本地空间，一次允许一个写入者。访问权限依赖操作系统。未提供身份认证、内置加密、防篡改审计、云同步、向量检索或自动发布。
- [适配指南](docs/adapters.md)提供 Codex 指令片段和 stdio 配置示例，以及 DSH 和 Muse 的手动接入流程。JSON-RPC 子集已做子进程测试，尚未完成真实客户端兼容性验收。
- 后续可用固定样例做跨客户端互操作测试，补充格式迁移和更多适配器。Claude Code、WorkBuddy 只列入后续候选。

本地运行 `python -m unittest discover -s tests -v`。另见[贡献指南](CONTRIBUTING.md)、[变更记录](CHANGELOG.md)和[安全问题报告](SECURITY.md)。

其他项目也可能使用 UniMM 缩写。引用本项目时请用 **UniShineAI · UniMM（Unified Memory Mesh，统一记忆网）** 加以区分。本项目不声称已注册商标。
