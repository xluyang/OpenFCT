<div align="center">

# OpenFCT

**面向嵌入式硬件的测试框架：把编排、判定、日志、报告做成通用底座，让每个团队只写自己的测试用例和设备适配。**

![Version](https://img.shields.io/badge/version-0.2.0b1-blue?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue?style=flat-square&logo=python&logoColor=white)
![License](https://img.shields.io/github/license/xluyang/OpenFCT)
![CI](https://github.com/xluyang/OpenFCT/actions/workflows/ci.yml/badge.svg)
![Last commit](https://img.shields.io/github/last-commit/xluyang/OpenFCT)
![Top language](https://img.shields.io/github/languages/top/xluyang/OpenFCT)
![Repo size](https://img.shields.io/github/repo-size/xluyang/OpenFCT)
![Stars](https://img.shields.io/github/stars/xluyang/OpenFCT?style=social)

</div>

如果你在做嵌入式 / 硬件测试：不想每换一块板子就重写测试编排，不想把阈值写死在板端脚本里，想要可回查的判定记录和 CI 可消费的报告 —— OpenFCT 把这些做成通用底座，你只需要提供**测试用例**、**通道适配器**和**板端脚本**三样东西。

## 目录

- [简介](#简介)
- [✨ 特性](#特性)
- [🚀 快速开始](#快速开始)
- [📦 安装](#安装)
- [📖 使用方法](#使用方法)
- [⚙️ 配置](#配置)
- [🏗️ 架构与工作原理](#架构与工作原理)
- [🧪 测试](#测试)
- [📂 目录结构](#目录结构)
- [❓ 常见问题](#常见问题)
- [⚠️ 故障排查](#故障排查)
- [🤝 贡献指南](#贡献指南)
- [📄 许可证](#许可证)
- [🙏 致谢](#致谢)
- [⭐ Star History](#star-history)

## 简介

硬件测试里真正重复、真正难做的不是"测什么"，而是"怎么把测试组织起来"：一条条用例怎么注册、排序、编排成批次；判定怎么记、证据怎么留、失败现场怎么回看；长跑日志怎么实时出、历史结果怎么查；换一套硬件，这些能不能不用重写。OpenFCT 把这些做成底座。

当前版本 **v0.2.0b1（第一个公开 Beta）**。核心编排已通过独立私有硬件项目的 SSH / UART / CAN 真机验证；参考适配器 `SshChannel` / `SerialChannel` 目前以离线测试为主，公共 Channel 契约仍需要第二套脱敏适配器进一步验证。已知缺口在 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) 中诚实列出。

### 三条对外契约（摘要）

| 契约 | 适配者提供 | 框架提供 |
|---|---|---|
| ① Case 插件 | 继承 `BaseCase`，实现 `run()`，用 `@register` 注册，判定走 `ctx.check()` | 注册、排序、选例、失败局部化、报告 |
| ② Channel 适配器 | 实现 `open / send / recv / close`，底层可以是串口、网络或私有协议 | 通道管理、`recv_until()` 分帧读取、资源协调 |
| ③ 设备上报协议 | 板端脚本输出 `MEASURE` 事实行：`MEASURE {"schema":1,"case":"DEMO-001","metrics":{"value":42}}` | 判据引擎解析事实并逐条判定 |

正式定义、版本策略与示例见 [CONTRACT.md](CONTRACT.md)。

## ✨ 特性

- 🔌 **硬件无关的通道抽象** — 适配器只需实现 `open / send / recv / close` 四个动作，框架不关心底层是串口、SSH、网络还是厂商私有协议，换硬件不重写编排。
- 🧭 **用例即 Python 插件** — 继承 `BaseCase` + `@register` 注册，`run()` 里逐条 `ctx.check()`；不做 DSL、不做万能配置引擎。
- ⚖️ **判据在主机、事实在设备** — 板端只上报 `MEASURE` 事实行，阈值写进 config；改判据不用重传脚本、不用重测。
- 🧵 **按行分帧读取** — `recv_until()` 自动重组串口 / 网络的分片输出，返回完整一行并把行尾之后的残余数据留给下次读取。
- 🛡️ **失败局部化** — 每条 case 独立执行、独立汇总，一项没接好不会把整批带红；`--stop-on-fail` 可选提前停止。
- 🚦 **开跑前环境预检** — `preflight()` 统一检查串口占用、设备在线等前置条件；预检不过整批中止或只跳过受影响用例，不算 FAIL。
- 📡 **结构化事件契约** — `run_start / case_start / check / log / case_end / run_end`，GUI 与 CI 订阅事件而非解析终端输出。
- 📦 **批次编排与并行调度** — `batch.steps` 顺序执行多步，`--parallel N` 并发跑互不抢资源的用例，资源锁保证互斥。
- 📊 **三种结果出口** — Markdown 报告、JUnit XML / TAP（供 CI 消费）、SQLite 三级落库（run / case / check），历史可回查。
- 🧹 **板端零依赖脚本** — `harness.sh` 只做输出协议，`on_exit` 注册退出清理（后注册先执行），单条 `run.sh` 可脱离框架手工复现。

## 🚀 快速开始

不碰任何硬件即可验证框架完整链路。要求 **Python ≥ 3.11**，核心框架**无第三方运行依赖**（标准库即可跑全部单测与自检）。

```bash
# 1. 装出 openfct 命令（可选；下文用模块方式调用，不装也能跑）
python -m pip install -e .

# 2. 跑单测与框架自检（不碰硬件）
python -m unittest discover -s tests       # 119 项
python -m openfct.cli --selftest           # 13 项

# 3. 列出示例用例、预览执行计划
python -m openfct.cli --cases-dir examples/cases --list
python -m openfct.cli --cases-dir examples/cases --plan --config examples/config.json

# 4. 离线跑一条示例（无需任何硬件）
python -m openfct.cli --cases-dir examples/cases --case DEMO-001 \
    --config examples/config.json --no-db

# 5. 跑一个批次（hello_world 模板）
python -m openfct.cli --batch examples/hello_world/batch.json --no-pause

# 6. 跑 19 条通用硬件 mock 用例（无需设备）
python -m examples.mock_suite.run
```

第 4 步预期输出：

```text
  PASS  DEMO-001         1/1 项

测试结果
====================================================================
PASS   DEMO-001         1/1 项  0.0s  示例：配置值校验
--------------------------------------------------------------------
PASS 1  FAIL 0  ERROR 0  SKIP 0   总计 1
```

十分钟上手路径、写第一条 case 的完整步骤见 [docs/QUICKSTART.md](docs/QUICKSTART.md)；含通道收发、`MEASURE` 判据、失败路径与自定义 Channel 注入的可运行示例见 [docs/ADAPTER_GUIDE.md](docs/ADAPTER_GUIDE.md)。

完整通用 FCT 模式集合见 [examples/mock_suite/README.md](examples/mock_suite/README.md)，覆盖电源、RTC、SPI、CAN、UART、I2C、无线、传感器、I/O、音频、以太网、USB、风扇/温度等 19 条无硬件用例。

## 📦 安装

**要求**：Python ≥ 3.11。核心框架无第三方运行依赖；可选适配器按需安装。

| 方式 | 命令 | 说明 |
|---|---|---|
| 源码可编辑安装 | `python -m pip install -e .` | 装出 `openfct` 命令，便于开发 |
| SSH 适配器 | `python -m pip install -e ".[ssh]"` | 额外安装 `paramiko>=3.0` |
| 串口适配器 | `python -m pip install -e ".[serial]"` | 额外安装 `pyserial>=3.5` |
| 开发依赖 | `python -m pip install -e ".[dev]"` | 含 `ruff` / `mypy` / `coverage` / `build` |

不安装时也可用 `python -m openfct.cli ...` 直接调用，无需额外依赖。

## 📖 使用方法

### CLI 参数

```text
python -m openfct.cli [选项]
```

| 选项 | 说明 |
|---|---|
| `--cases-dir DIR` | 用例目录，可重复；默认 `cases` 或 `examples/cases` |
| `--case TOKEN` | 点名运行：精确 id → 标签 → id 前缀三级匹配，可重复 |
| `--all` | 运行所有启用的用例 |
| `--config FILE` | JSON 配置文件（判据、case 参数、全局环境） |
| `--db FILE` | SQLite 结果库路径（默认 `results.db`） |
| `--no-db` | 不落库 |
| `--report FILE` | 输出 Markdown 报告 |
| `--junit FILE` | 输出 JUnit XML（供 CI） |
| `--tap FILE` | 输出 TAP（供 CI） |
| `--batch FILE` | 批次配置（`batch.steps` 清单） |
| `--no-pause` | 批次步骤之间不等待回车 |
| `--stop-on-fail` | 首条失败后提前停止 |
| `--parallel N` | 并行执行的最大用例数 |
| `--mock TEXT` | 模拟通道的回复，用于离线演示 |
| `--list` | 列出已发现的用例 |
| `--plan` | 打印执行计划（含配置校验） |
| `--selftest` | 框架自检，不碰硬件 |
| `--verbose` | 展开每条 check |

退出码：`0` 全部 PASS，`1` 有 FAIL，`2` 配置 / 预检错误，`130` 被中断。

### 写一条用例

```python
from openfct import BaseCase, Param, register


@register(id="MY-001", title="采样范围检查", tags=("smoke",))
class SamplingCase(BaseCase):
    order = 10
    params_schema = {"minimum": Param(float, minimum=0)}

    def run(self, ctx) -> None:
        ctx.send("READ_SAMPLE")
        raw = ctx.recv_until(timeout=3.0).strip()
        value = float(raw)
        ctx.check("采样值不低于下限", value >= ctx.params["minimum"],
                  f"value={value}, minimum={ctx.params['minimum']}")
```

### 程序化使用

```python
from pathlib import Path

from openfct import Session, SessionOptions
from my_adapter import MyChannel

opts = SessionOptions(
    case_dirs=[Path("my_cases")],
    case_tokens=["MY-001"],
    config_path=Path("my_config.json"),
)
session = Session(opts, channel=MyChannel(...))
plan = session.prepare()
if not plan.ok:
    raise SystemExit("准备失败：" + "; ".join(plan.errors))
result = session.run()
raise SystemExit(0 if result.status.value == "PASS" else 1)
```

## ⚙️ 配置

框架只统一配置的**归属、命名和校验**，不统一测试步骤的形态。三类配置：

| 类别 | 路径 | 谁来解释 |
|---|---|---|
| 全局环境 | 顶层自定义段（连接、路径、板型等） | 通道适配器 / case 自己 |
| 判据 | `criteria.cases.<CASE ID>` | 框架判据引擎统一解释 |
| case 专属参数 | `cases.<CASE ID>.params` | case 声明 `params_schema`，框架校验 |

```json
{
  "cases": {
    "DEMO-001": { "params": { "value": 42 } }
  },
  "criteria": {
    "cases": {
      "DEMO-003": [
        { "metric": "value", "op": ">=", "value": 40, "title": "测量值达到下限" }
      ]
    }
  }
}
```

`ctx.params` 是校验通过、已填入默认值的参数字典；`Param` 支持 `type / required / default / choices / minimum / maximum / description`。运行级白名单 / 黑名单用 `run.enabled_cases` / `run.disabled_cases`。完整约定见 [docs/CONFIG_CONTRACT.md](docs/CONFIG_CONTRACT.md)。

## 🏗️ 架构与工作原理

三层边界把"一个脚本跑完所有事"的坑隔离开：

```mermaid
flowchart LR
    subgraph Host["主机层 · Python"]
        A["CLI / 入口"] --> B["Session 编排"]
        B --> C["注册表 / Runner"]
        B --> D["判据引擎"]
        D --> E["报告 / SQLite 落库"]
    end
    subgraph Ch["Channel 适配器"]
        F["open · send · recv · close"]
    end
    subgraph Dev["设备端 · shell"]
        G["cases/<CASE-ID>/run.sh"] --> H["_lib/harness.sh"]
    end
    C -->|"命令 / 脚本"| F
    F --> G
    H -->|"MEASURE 事实行 / 结果行"| F
    F -->|"输出"| D
```

关键设计决策：

- **判据在主机，事实在设备**：阈值属于需求和配置，不属于脚本；改判据不重传脚本、不重测。
- **一条 case 一个目录**：板端脚本高内聚，改一条不碰其余，单条可脱离框架 `bash ./run.sh` 手工复现。
- **设备端一次性脚本，不做常驻 agent**：设备端零依赖，裁剪系统可直接跑，无版本漂移、故障天然隔离。
- **连接复用 + 会话隔离**：进程内复用一条连接，每条 case 开独立执行会话，既有效率又有隔离。
- **三级结果粒度**：`run / case / check` 三级落库，每一条判据各记一次 `ctx.check()`，这是"可追溯"的基础。

更多取舍与已知缺口见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 🧪 测试

```bash
python -m unittest discover -s tests   # 121 项单测，离线通过
python -m openfct.cli --selftest       # 13 项框架自检，不碰硬件
python -m ruff check openfct tests     # 代码风格
python -m mypy openfct                 # 类型检查
python -m coverage run -m unittest discover -s tests && python -m coverage report --fail-under=85
python -m build                        # 构建 sdist / wheel
```

CI 工作流（`.github/workflows/ci.yml`）在 Ubuntu 与 Windows、Python 3.11 / 3.12 / 3.13 矩阵上跑 lint、类型检查、单测、自检、离线 demo、板端 harness demo、覆盖率与构建冒烟测试。

## 📂 目录结构

```text
openfct/
├── openfct/                  # 框架内核
│   ├── cli.py                # 命令行入口（只做参数解析和退出码）
│   ├── session.py            # Session 编排：prepare / run 分离
│   ├── runner.py             # 执行器：选例、排序、失败局部化
│   ├── registry.py           # 用例注册与发现
│   ├── case.py               # BaseCase / CaseContext / ContextFactory
│   ├── channel.py            # Channel 契约 + MockChannel / NullChannel
│   ├── criteria.py           # 判据引擎（MEASURE schema 1）
│   ├── config.py             # 配置校验与运行级过滤
│   ├── batch.py              # 批次编排与计划预览
│   ├── db.py                 # SQLite 三级结果落库
│   ├── report.py             # Markdown 报告
│   ├── junit.py / tap.py     # JUnit / TAP 导出
│   ├── ssh_channel.py        # SshChannel（paramiko 可选依赖）
│   ├── serial_channel.py     # SerialChannel（pyserial 可选依赖）
│   ├── schema.py             # Param / params_schema 校验
│   └── _selftest.py          # 框架自检
├── examples/                 # 合成示例（不含真实硬件信息）
│   ├── cases/                # DEMO-001 / 002 / 003 三条 demo
│   ├── hello_world/          # 10 分钟上手模板
│   ├── config.json           # demo 配置（含判据）
│   ├── run_with_custom_channel.py  # Channel 注入示例
│   └── target_scripts/       # 板端 harness.sh + 参考 run.sh
├── docs/                     # 契约与使用文档
├── tests/                    # 121 项单测
├── CONTRACT.md               # 三条对外契约（正式定义）
└── pyproject.toml            # 打包与工具配置
```

## ❓ 常见问题

<details>
<summary>它和 pytest / unittest 有什么不同？</summary>

pytest / unittest 是通用软件测试框架，OpenFCT 专注于**硬件测试的组织问题**：用例注册与点名、设备通道抽象、`MEASURE` 事实上报、主机判据、板端脚本、结构化事件、三级结果落库和 CI 导出。用例本身仍是 Python，不引入新 DSL。
</details>

<details>
<summary>需要设备端安装 Python 或守护进程吗？</summary>

不需要。板端只需一个 POSIX shell（`harness.sh`），每条 case 推一个脚本、执行一次、进程退出，设备上不留状态、无版本漂移。
</details>

<details>
<summary>为什么阈值不写在板端脚本里？</summary>

阈值属于需求和配置，应该和 CASE ID、需求 ID 同处一处。写进脚本会导致改判据要改脚本、重传、重测三处不同步。OpenFCT 让板端只报 `MEASURE` 事实，主机按 config 判定。
</details>

<details>
<summary>设备输出分片到达，读到的只有半行怎么办？</summary>

不要假设一次 `recv()` 就是完整一行。用 `ctx.recv_until(terminator="\n", timeout=3.0)`，它会持续读取直到凑出完整行，并把行尾之后的残余数据自动保留给下次读取；超时返回已收到的部分。
</details>

<details>
<summary>测量值缺失或为 null 会怎么判？</summary>

一律判 FAIL，不会误判通过。`null` 表示"测了但没拿到"，判据引擎不会默认其为通过。
</details>

<details>
<summary>做 GUI 或 CI 时如何拿到结果？</summary>

订阅 `Session` 的结构化事件（`run_start / case_start / check / log / case_end / run_end`），不要解析终端输出。字段契约见 [docs/EVENTS.md](docs/EVENTS.md)。
</details>

## ⚠️ 故障排查

| 现象 | 根因 | 处理方案 |
|---|---|---|
| `--list` 看不到用例 | 目录传错，或文件名以下划线开头 | 模板文件不会被加载；确认 `--cases-dir` 与文件名 |
| 连不上设备却判 FAIL | 环境问题被当成测试失败 | 用例应 `ctx.skip()` 而非 `ctx.check(False)`；检查 Channel 实现 |
| 一条 case 红一片 | 用大脚本 + `--only` 分发 | 改为一 case 一目录，失败局部化 |
| 有测量值却判 FAIL | schema / case 不匹配，或测量为 `null` | 检查 `MEASURE` 行的 `case` 字段与 config 判据；`null` 一律 FAIL |
| 收到的数据只有半行 | 设备输出分片 | 用 `ctx.recv_until()` 读到完整行再处理 |
| 临时目录删不掉 | SQLite 连接未关闭 | 框架内已用 `_connection()` 显式关闭；确认落库连接被正确释放 |
| 未知配置过滤规则静默失效 | 旧版 bug（0.2 已修复） | 升级到 v0.2.0b1，`--plan` 会报出未知规则 |

## 🤝 贡献指南

见 [CONTRIBUTING.md](CONTRIBUTING.md)。参与即表示同意 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

契约还在收敛期，现在最有价值的贡献是**评审 [CONTRACT.md](CONTRACT.md)**：

- Case 插件的最小接口够不够？缺什么？
- Channel 适配器的四个动作（`open / send / recv / close`）能否覆盖你的硬件？
- `MEASURE` 事实行的字段设计是否够用？

请提 issue 而不是直接改契约——它影响所有未来的适配者。契约变更必须先 issue 讨论，见 [CONTRACT.md](CONTRACT.md) 的变更流程。

## 📄 许可证

[MIT](LICENSE) © 2026 luyang

## 🙏 致谢

- [paramiko](https://www.paramiko.org/) —— `SshChannel` 参考适配器的 SSH 实现（可选依赖）
- [pyserial](https://github.com/pyserial/pyserial) —— `SerialChannel` 参考适配器的串口实现（可选依赖）
- [Contributor Covenant](https://www.contributor-covenant.org/) —— 行为准则蓝本

## ⭐ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=xluyang/OpenFCT&type=Date)](https://star-history.com/#xluyang/OpenFCT&Date)
