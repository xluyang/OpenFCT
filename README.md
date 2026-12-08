# hwtestkit

> 面向嵌入式硬件的测试框架：把**编排、判定、日志、报告**做成通用底座，
> 让每个团队只写自己的**测试用例**和**板端适配**。

许可证：[MIT](LICENSE) · Python ≥ 3.11（代码迁入后）

---

## 当前状态：文档骨架阶段

本仓库**目前只有文档，没有代码**。这是有意为之的第一步：先把边界和契约定清楚，
再搬代码。代码来自一个已跑通真板的工程，迁移计划见 [docs/ROADMAP.md](docs/ROADMAP.md)。

| 阶段 | 状态 |
|---|---|
| 文档骨架 + 契约定义 | ✅ 当前 |
| 框架代码迁入 | ⬜ 下一步 |
| 去品牌化（去掉 `a2000_zhenyu_cob` 前缀） | ⬜ 计划中 |
| 第二块板适配验证 | ⬜ 计划中 |
| 正式发布 | ⬜ 计划中 |

因此下文的接口、命令、目录结构**描述的是目标形态**，多数还不能在当前仓库运行。
想先看完整可运行工程，见 ROADMAP 中列出的来源工程。

## 它解决什么问题

硬件测试里真正重复、真正难做的不是"测什么"，而是"怎么把测试组织起来"：

- 一条条用例怎么注册、怎么点名、怎么排序、怎么编排成批次
- 判定怎么记、证据怎么留、失败现场怎么回看
- 长跑过程中日志怎么实时出、历史结果怎么查
- 换一块板子，上面这些能不能不用重写

`hwtestkit` 把这些做成底座。适配者只需要提供三样东西：**用例**、**通道适配器**、**板端脚本**。

## 三条对外契约（摘要）

1. **Case 插件** — 继承 `BaseCase`，实现 `run()`，用 `@register` 注册；判定用 `ctx.check()`。
2. **Channel 适配器** — 实现 `open / send / recv / close`；框架不关心它是 SSH、串口还是 JTAG。
3. **板端上报协议** — 一行结构化事实：
   `MEASURE {"schema":1,"case":"WIFI-001","metrics":{"rssi_dbm":-73}}`

正式定义、版本协商、示例见 [CONTRACT.md](CONTRACT.md)。

## 设计原则

- **判据在主机，事实在板端**：阈值属于配置和需求，不属于脚本。改判据不用重传脚本。
- **一 case 一目录**：板端脚本高内聚，改一条不碰其余。
- **失败只落在一条**：每条 case 独立执行、独立汇总，一项没接线不会把整批带红。
- **有主张，不做万能配置引擎**：Python 就够表达用例，不造 DSL。
- **可手工复现**：板端脚本能脱离框架单独 `bash ./run.sh`，现场排障不依赖上位机。

## 文档索引

| 文档 | 内容 |
|---|---|
| [CONTRACT.md](CONTRACT.md) | 三条契约的正式定义、版本策略、示例 |
| [docs/QUICKSTART.md](docs/QUICKSTART.md) | 上手路径；如何写自己的第一条 case（代码迁入后适用） |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 分层、数据流、为什么这样切 |
| [docs/ROADMAP.md](docs/ROADMAP.md) | 代码迁入、去品牌化、第二块板验证 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 如何贡献 |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | 贡献者公约 |

## 现在最需要的反馈

契约还在收敛期，最有价值的贡献是**评审 [CONTRACT.md](CONTRACT.md)**：

- Case 插件的最小接口够不够？缺什么？
- Channel 适配器的四个动作（`open/send/recv/close`）能否覆盖你的硬件？
- `MEASURE` 事实行的字段设计是否够用？

请提 issue，而不是直接改契约——它影响所有未来的适配者。

## 贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。参与即表示同意 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

## 许可证

[MIT](LICENSE) © 2026 luyang
