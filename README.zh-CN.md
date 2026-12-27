# UniMM · Unified Memory Mesh 统一记忆网

[English](README.md) · **UniShineAI** · 源码版需 Python 3.11+ · [MIT](LICENSE)

换工具时，项目的来龙去脉可以一起交接。**Muse** 看多项目总览，**Codex** 从单项目交接包接手任务，**DeepSeek Harness（DSH）** 根据执行证据提出更新。负责人可以对照原文和新文，再决定是否采纳。

原始 JSON 留在本机。Agent 默认读取分级、脱敏的 Markdown 视图，也可以使用实验性的本地 stdio 接口。唯一的写工具只能创建待批准提案。负责人需要分别执行批准和应用，核心条目才会改变。运行时只用 Python 标准库，无需账号、数据库或云服务。

[文件协议](docs/protocol.md) · [适配器](docs/adapters.md) · [交接格式](docs/handoff-format.md) · [安全边界](docs/security.md)

[![UniMM 项目总览（虚构演示数据）。Inklint、Moonreel 和 Reedboard 各有一项待办和一条告警。](docs/images/board/overview.zh-CN.webp)](docs/images/board/overview.zh-CN.webp)

**看状态** · Inklint 的十条标题样例已全部通过，文件读取仍待验证。 *（虚构演示数据）*

## Windows x64 预览版下载

**无需安装 Python。** 选择安装包或便携版，运行前请核对 [SHA256 校验值](https://github.com/unishineai/unimm/releases/download/windows-v0.2.0-preview.1/SHA256SUMS.txt)。

- [安装包（EXE，8.04 MB）](https://github.com/unishineai/unimm/releases/download/windows-v0.2.0-preview.1/UniMM-0.2.0-windows-x64-setup.exe) · 安装后从开始菜单打开 UniMM。
- [便携版（ZIP，8.57 MB）](https://github.com/unishineai/unimm/releases/download/windows-v0.2.0-preview.1/UniMM-0.2.0-windows-x64-portable.zip) · 完整解压后双击 `unimm.exe`。

> **安装程序和 `unimm.exe` 均未签名。** Windows SmartScreen 可能显示警告。尚未在全新 Windows 账户或干净虚拟机中验收。[校验步骤与预览版说明](https://github.com/unishineai/unimm/releases/tag/windows-v0.2.0-preview.1)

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

## 打开只读看板（实验性）

**默认看板仅供有权查看整个空间的负责人使用。** 你能看到私有（`private`）、项目内（`project`）、指定共享（`shared`）和公开（`public`）记录的原文。系统会遮盖能识别出的敏感字段。请勿外传负责人视图。

完成上手示例后，在仓库根目录任选一条命令运行，无需安装。

```sh
python -m unimm board mesh-demo
python -m unimm board mesh-demo --lang en --no-browser --port 8765
```

服务只监听本机 `127.0.0.1`，默认自动选择端口并打开浏览器。用 `--port` 指定端口，用 `--no-browser` 让终端打印网址供你手动打开。界面默认中文（`--lang zh`），可在页面上切换中英文。看板不加载外部资源。重新加载网页会重读空间，在终端按 Ctrl+C 可关闭服务。

| 功能 | 可以查看什么 |
| --- | --- |
| 总览 | 对照各项目进展。 |
| 项目详情 | 查看一个项目的决定、风险和下一步。 |
| 变化流 | 查看最近 24 小时的变化、翻阅历史、对照新旧原文。 |
| 待审批队列 | 查看待审提案和已批准但尚未应用的提案。 |
| 健康检查 | 沿用 `doctor` 的检查规则，查看证据是否陈旧、记录是否冲突、观察文件是否缺失或不一致。 |
| 交接包 | 负责人的交接包沿用命令行 `handoff` 的过滤规则，排除 `private` 和 `shared` 条目。受限预览只显示各自范围内的内容。 |
| 搜索 | 跨项目查找当前条目。已过期或被替换的旧条目请到历史中查看。 |

截图展示的是这三个项目在后续评审时的状态。刚运行 `demo` 时，待审批队列为空。

[![Inklint 项目详情（虚构演示数据）。已核实的决策下方列出来源 Muse、更新时间和排版评审记录。](docs/images/board/inklint.zh-CN.webp)](docs/images/board/inklint.zh-CN.webp)

**查依据** · 为什么保留全角空格？Muse 记录的决策解释了这些空格的排版用途。 *（虚构演示数据）*

看板不能编辑或批准变更。提案目标已变更或过期时，队列会提示冲突并隐藏失效命令。复制命令后请先核对再执行。路径 `.` 表示在空间根目录运行。未安装 UniMM 时，请留在源码仓库根目录，把 `.` 换成空间路径，例如 `mesh-demo`。普通 `approve` 只表示允许变更，亲自核过证据后才加 `--verify`。应用变更还需单独执行 `apply`。

[![UniMM 待审批队列（虚构演示数据）。Inklint 的决策原文和新文并排显示，下方是修改理由和十条样例的测试摘要。](docs/images/board/review.zh-CN.webp)](docs/images/board/review.zh-CN.webp)

**审提案** · DSH 建议保留十条回归用例。对照决策原文和提议的新文，核对测试结果。 *（虚构演示数据）*

按 `/` 可以搜索，在搜索框内按 Esc 退出搜索。浏览器禁止访问剪贴板时，看板会自动选中文字，方便手动复制。页面需要启用本地 JavaScript。切换界面语言时，记忆和交接包保留原文。

**离线 HTML 文件可能含有敏感内容，包括折叠或筛选后看不到的记录。** 请在所有空间和其他导出目录之外选择一个新目录或空目录。直接打开生成的单文件 `index.html` 即可离线查看。快照不会自动更新，需要最新内容时请重新导出到新目录。

```sh
python -m unimm board mesh-demo --static .work/mesh-board
python -m unimm board mesh-demo --public --static .work/mesh-board-public
python -m unimm board mesh-demo --audience muse --static .work/mesh-board-muse
```

第一份仅限负责人保管。第二份只含当前有效且已验证的公开摘要，并以别名替代本地标识。第三份只显示明确共享给 `muse` 的当前记录。后两种受限视图均不展示提案，也不检查负责人的本地观察批次。去掉 `--static DIR` 即可在浏览器中预览相应范围。外发前请人工复查整份文件并取得授权。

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

本地总览适合有权查看整个空间的负责人。接手者只需了解一个项目时，给他经审核的单项目交接包，并在文件系统层面隔离原始目录。Markdown 观察视图、命令行搜索、交接包和 stdio 读取均排除 `private` 条目。`shared` 只导出预先指定给该接收者的记录。公开预览只取当前有效、已验证且事先写好公开摘要的 `public` 条目，并替换本地标识。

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
