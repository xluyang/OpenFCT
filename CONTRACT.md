# openfct 对外契约

本文定义适配者与框架之间的边界。**契约变更必须先提 issue 讨论**——它影响所有已有实现。

版本：draft-2（2026-12-10）。三条契约的状态不同，见每节末尾的"成熟度"。

---

## 契约总览

```
   适配者提供                      框架提供                    适配者提供
┌────────────────┐        ┌──────────────────────┐      ┌──────────────────┐
│ 板端 run.sh    │──③──→ │ 判据引擎 / 判定      │←①── │ cases/*.py       │
│ MEASURE 事实行 │        │ 编排 / 日志 / 报告   │      │ @register        │
└────────────────┘        └──────────┬───────────┘      └──────────────────┘
                                     │ ②
                          ┌──────────▼───────────┐
                          │ Channel 适配器       │ ← 适配者实现
                          │ 串口 / 网络 / 私有协议│
                          └──────────────────────┘
```

---

## 契约 ① Case 插件

### 必须实现

```python
from openfct import BaseCase, CaseContext, register

@register(
    id="DEMO-001",             # 全局唯一，稳定不变
    title="示例用例",
    tags=("demo", "smoke"),    # 用于 --case 选例
    budget=30.0,               # 预计耗时（秒）
)
class DemoCase(BaseCase):
    order = 10                 # 执行顺序（数字越小越早）
    needs_transport = False    # 是否占用框架主通道

    def run(self, ctx: CaseContext) -> None:
        ok = ...               # 采集事实或执行动作
        ctx.check("采样有效", ok, "证据文本")
```

### 语义约定

| 方法 / 属性 | 语义 |
|---|---|
| `@register(id=...)` | 稳定唯一标识；改名等于新增一条用例，历史记录断开 |
| `order` | 排序键；同值按 id 字典序兜底 |
| `tags` | 支持 `--case` 精确 id → 标签 → id 前缀三级匹配 |
| `needs_transport` | 声明是否占用框架主通道；占用时由框架协调资源 |
| `preflight(cfg)` | 类级环境预检（写成 staticmethod/classmethod）。返回 `None` 或空列表表示可跑；返回字符串或字符串列表表示拒绝原因。默认整批中止；适配器可设置 `preflight_abort=False`，只把受影响的用例记为 SKIP |
| `setup(ctx)` | 建连接、准备资源；`ctx.skip()` 表示环境问题，不算失败 |
| `run(ctx)` | 执行并逐条 `ctx.check()` |
| `teardown(ctx)` | 恢复现场（可选） |

### 判定的两条路径

**路径 A：判据驱动（推荐）** — config 里给该 CASE ID 配 `criteria.cases`，板端上报 `MEASURE` 事实行：

```json
"criteria": {
  "cases": {
    "DEMO-001": [
      {"metric":"value","op":">=","value":1,"title":"采样值 >= 1"}
    ]
  }
}
```

框架逐条 `ctx.check()`，测量缺失或为 `null` 一律判 FAIL（不会误判通过）。

**路径 B：结果行判定（兼容旧脚本）** — 未配判据时，按板端汇总区行首
`name PASS|FAIL detail` 判定；过程行 `[PASS]` 与失败明细 `✗` 不参与。
该路径依赖板端 `harness.sh` 参考实现（`examples/target_scripts/_lib/harness.sh`）。

### 成熟度

✅ 注册表 / `BaseCase` / `CaseContext` / `Runner` / `Session` 已实现；单测覆盖
PASS / FAIL / SKIP / ERROR 派生、失败局部化、`stop_on_fail`、判据自动接入、
`preflight` 环境预检与结构化事件发射。

---

## 契约 ② Channel 适配器

### 最小接口

适配者实现一个通道对象，框架只依赖这四个动作：

```python
class Channel:
    def open(self) -> None: ...        # 建立连接；失败抛异常或返回 False
    def send(self, data: str) -> None: ...
    def recv(self, timeout: float) -> str: ...
    def close(self) -> None: ...       # 必须可重入
```

框架在四个动作之上提供可选的 `recv_until(terminator="\n", timeout=1.0)`：
它反复调用 `recv()` 直到凑出 terminator，返回完整一行（含 terminator），
并把行尾之后的残余数据暂存给下一次读取。设备按行输出（如 `MEASURE` 行）时
应优先使用它，而不是假设一次 `recv()` 就是完整一行。超时返回已收到的部分。

框架不规定通道的具体形态：串口、网络、USB、厂商私有调试协议都可以，
只要能发送命令并回收输出。建议**连接复用**：进程内保持一条连接，
每条 case 只开独立会话，既有连接效率又有故障隔离。

### 事件：GUI / CI 的接入面

框架在编排过程中发射结构化事件；入口方订阅事件而不是解析终端输出。
事件名、字段与顺序见 [docs/EVENTS.md](docs/EVENTS.md)。

### 预检约定

- 需要独占资源的 case 应在 `preflight(cfg)` 中检查前置条件；开跑前由框架统一汇总。
- 连不上设备是**环境问题**，用例应 `ctx.skip()`，不是 FAIL。

### 成熟度

🚧 接口已定义，内置 `NullChannel` / `MockChannel` 供离线自检，
`SshChannel` / `SerialChannel` 为参考适配器（paramiko / pyserial 可选依赖，
均不改核心即可接入）；真实硬件适配器由适配者提供，实机验证建议投产前完成。

---

## 契约 ③ 设备上报协议

### 结构化事实行（schema 1）

板端脚本只上报事实，不做阈值判定。每行格式：

```
MEASURE {"schema":1,"case":"DEMO-001","metrics":{"count":4,"value":42}}
```

| 字段 | 类型 | 约束 |
|---|---|---|
| `schema` | int | 必须为 `1`；其他版本忽略 |
| `case` | string | 必须与 CASE ID 一致，否则忽略 |
| `metrics` | object | key 为字符串；value 为 number / bool / null / string |

规则：

- 多行 MEASURE 会合并，同名 metric 以最后一行为准
- `null` 表示"测了但没拿到"，判据判 FAIL，不会误判通过
- 一行内可上报多个指标；建议一次采集一行

### 参考实现（bash）

```bash
source "$(dirname "$0")/../_lib/harness.sh"
harness_init "DEMO-001" "$@"

measure "count=4" "value=42"
# → MEASURE {"schema":1,"case":"DEMO-001","metrics":{"count":4,"value":42}}

res "demo_result" PASS "采集完成"
on_exit "还原现场"          # 退出时执行，后注册先执行
finish
```

`measure` 规则：纯数字不加引号；字符串加引号；`null/true/false` 保持字面量。

### 兼容结果行

`finish` 打印的汇总行 `name PASS|FAIL detail` 仍保留，用于：

- 人工阅读报告
- 未配判据的 case 走旧路径判定
- 现场脱离框架手工 `bash run.sh` 时看结果

### 目录约定

```
target_scripts/
├── _lib/harness.sh              # 输出协议骨架（只管格式，不含测试逻辑）
└── cases/<CASE-ID>/run.sh       # 一条 case 一个目录，自包含
```

### 成熟度

✅ schema 1 解析、判据计算、缺失/`null` 判 FAIL 已实现并有单测；
`Session.run()` 会把用例 transcript 自动喂给判据引擎，无需用例手动调用。
板端 `harness.sh` 参考实现已落地于 `examples/target_scripts/_lib/harness.sh`。

---

## 版本与兼容策略

1. **契约版本写在数据里**（`schema`），不靠框架猜测。
2. **新增字段向后兼容**：旧框架忽略不认识的新字段。
3. **破坏性变更必须升主版本**，并提供至少一版兼容期。
4. **判据变更不改契约**：config 是数据，不是接口。

## 变更流程

1. 提 issue 说明动机与影响范围
2. 达成共识后改 `CONTRACT.md`，标注版本与日期
3. 实现 + 单测 + 参考实现同步更新
4. 不遵守以上步骤的 PR 不予合并
