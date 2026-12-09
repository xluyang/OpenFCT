# OpenFCT

> 面向嵌入式硬件的测试框架：把**编排、判定、日志、报告**做成通用底座，
> 让每个团队只写自己的**测试用例**和**设备适配**。

许可证：[MIT](LICENSE) · Python ≥ 3.11

---

## 当前状态：v0.2.0b1，第一个公开 Beta

框架内核与配套工程已落地：用例注册、`Session` 编排层、执行器、判据引擎、
结构化事件、环境预检、批次编排与并行调度、报告、三级结果落库、JUnit/TAP 导出、
CLI。`SshChannel` / `SerialChannel` 两个参考适配器与板端 `harness.sh` 已就绪。
一个独立私有硬件适配项目已经通过 SSH、UART 和 CAN 真机验证，证明核心编排、
设备部署、逐项判定和报告链路可以落地；公共 Channel 契约仍需要第二套脱敏适配器。

| 阶段 | 状态 |
|---|---|
| 文档骨架 + 契约定义 | ✅ |
| 核心框架实现（注册表 / 执行器 / 判据引擎） | ✅ 当前 |
| 参考适配器（`SshChannel` / `SerialChannel` / `MockChannel`） | ✅ |
| 批次编排 + 并行调度 + JUnit/TAP 导出 | ✅ |
| 板端 `harness.sh` 参考实现（含 `on_exit` 清理钩子） | ✅ 当前 |
| 独立硬件项目实机验证（SSH / UART / CAN） | ✅ |
| 公共 Channel 第二适配器 | ⬜ 建议 |
| 首次发布 / 当前 Beta | ✅ v0.1.0 / v0.2.0b1 |

0.2 Beta 新增了适配器所需的扩展缝：`ContextFactory`、运行级用例白/黑名单、
逐用例预检范围、批次默认值、真实计划预览、配置排除步骤、不可变报告目录，
以及默认拒绝未知 SSH 主机密钥的安全策略。

## 它解决什么问题

硬件测试里真正重复、真正难做的不是"测什么"，而是"怎么把测试组织起来"：

- 一条条用例怎么注册、怎么点名、怎么排序、怎么编排成批次
- 判定怎么记、证据怎么留、失败现场怎么回看
- 长跑过程中日志怎么实时出、历史结果怎么查
- 换一套硬件，上面这些能不能不用重写

`openfct` 把这些做成底座。适配者只需要提供三样东西：**用例**、**通道适配器**、**板端脚本**。

## 三条对外契约（摘要）

1. **Case 插件** — 继承 `BaseCase`，实现 `run()`，用 `@register` 注册；判定用 `ctx.check()`。
2. **Channel 适配器** — 实现 `open / send / recv / close`；框架不关心底层是串口、网络还是厂商私有协议。
3. **设备上报协议** — 一行结构化事实：
   `MEASURE {"schema":1,"case":"DEMO-001","metrics":{"value":42}}`

正式定义、版本协商、示例见 [CONTRACT.md](CONTRACT.md)。

## 快速验证（不需要硬件）

```bash
python -m pip install -e .                       # 可选，装出 openfct 命令
python -m unittest discover -s tests             # 119 项单测
python -m openfct.cli --selftest               # 13 项框架自检
python -m openfct.cli --cases-dir examples/cases --case DEMO-001 \
    --config examples/config.json --no-db        # 离线跑一条示例
python -m openfct.cli --batch examples/hello_world/batch.json --no-pause  # 批次
```

## 设计原则

- **判据在主机，事实在设备**：阈值属于配置和需求，不属于脚本。改判据不用重传脚本。
- **一 case 一目录**：板端脚本高内聚，改一条不碰其余。
- **失败只落在一条**：每条 case 独立执行、独立汇总，一项没接好不会把整批带红。
- **有主张，不做万能配置引擎**：Python 就够表达用例，不造 DSL。
- **可手工复现**：板端脚本能脱离框架单独 `bash ./run.sh`，现场排障不依赖上位机。

## 文档索引

| 文档 | 内容 |
|---|---|
| [CONTRACT.md](CONTRACT.md) | 三条契约的正式定义、版本策略、示例 |
| [docs/CONFIG_CONTRACT.md](docs/CONFIG_CONTRACT.md) | 配置三类归属、参数 schema 与校验 |
| [docs/QUICKSTART.md](docs/QUICKSTART.md) | 上手路径；如何写自己的第一条 case |
| [docs/ADAPTER_GUIDE.md](docs/ADAPTER_GUIDE.md) | mock 流程与自定义 case / Channel 适配教程 |
| [docs/BATCH.md](docs/BATCH.md) | 批次编排与并行执行 |
| [docs/EVENTS.md](docs/EVENTS.md) | 结构化事件契约：GUI / CI 接入面 |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 分层、数据流、为什么这样切 |
| [docs/ROADMAP.md](docs/ROADMAP.md) | 实现顺序与门槛 |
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
