# 三个虚构项目 / Three fictional projects

这些项目、角色、试拍和样机记录均为演示设定。来源中的工具名表示模拟分工，不代表已接入外部服务。每次演示从 [JSON 模板](../../src/unimm/fictional.json) 生成独立数据，运行时补齐时间和空间信息。

All projects, roles and observations are fictional. Tool labels describe a simulated workflow. The demo fills in timestamps and space metadata from the [bundled fixture](../../src/unimm/fictional.json).

| ID | 项目与待办 | Sample task |
| --- | --- | --- |
| **inklint** | 开源标题检查器，核验中英混排标题 | Check trailing spaces in bilingual headings. |
| **moonreel** | 月台定格短片，补拍四格低光样片 | Review sign readability in four dimly lit shots. |
| **reedboard** | 无源纸板旋钮，记录二十轮转动后的偏移 | Measure pointer drift over twenty cycles. |

## Inklint

[cases.json](cases.json) 的每个 text 值都是一条已移除行结束符的标题。只有最后一个字符是 ASCII 空格或制表符才应命中。保留全角空格、不换行空格、内部空白和空字符串。逐条对照 trailing_space，不改写输入或预期值。十条样例中应有四条命中。通过这些用例不能说明文件换行处理已通过。

Each text value in [cases.json](cases.json) is a heading without line terminators. Only a final ASCII space or tab counts. Check each expected trailing_space flag without editing the input. Four of ten headings should match. These cases do not test file parsing.

从仓库根目录执行以下命令。检查器仅读取虚构样例，输出逐行对比的统计结果。只要有误报或漏报就返回非零退出码。

Run from the repository root. The read-only [checker](check_headings.py) compares each case against its label and exits nonzero for a false positive or missed case.

```sh
python examples/fictional-projects/check_headings.py
```

The expected flagged rows are 2, 3, 4 and 10. See the [review loop](../../README.md) or [中文演示](../../README.zh-CN.md) to record the result.
