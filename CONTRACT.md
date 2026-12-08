# hwtestkit 对外契约

本文定义适配者与框架之间的边界。**契约变更必须先提 issue 讨论**——它影响所有已有实现。

版本：draft-1（2026-12-08）。三条契约的状态不同，见每节末尾的"成熟度"。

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
                          │ SSH / UART / PTY ... │
                          └──────────────────────┘
```

---

## 契约 ① Case 插件

### 必须实现

```python
from bst_a2000_zhenyu_cob_testkit import BaseCase, CaseContext, register

@register(
    id="MYCASE-001",           # 全局唯一，稳定不变
    title="一句话说明",
    tags=("myboard", "spi"),   # 用于 --case 选例
    budget=30.0,               # 预计耗时（秒）
)
class MyCase(BaseCase):
    order = 10                 # 执行顺序（数字越小越早）
    needs_transport = False    # 是否占用框架主通道

    def run(self, ctx: CaseContext) -> None:
        ok = ...               # 采集事实或执行动作
        ctx.check("判据名称", ok, "证据文本")
```

### 语义约定

| 方法 / 属性 | 语义 |
|---|---|
| `@register(id=...)` | 稳定唯一标识；改名等于新增一条用例，历史记录断开 |
| `order` | 排序键；同值按 id 字典序兜底 |
| `tags` | 支持 `--case` 精确 id → 标签 → id 前缀三级匹配 |
| `needs_transport` | 占用框架主通道；本项目的用例均为 `False`（自带通道） |
| `preflight(cfg)` | 返回 `None` 表示可跑，返回字符串表示拒绝原因 |
| `setup(ctx)` | 建连接、准备资源；`ctx.skip()` 表示环境问题，不算失败 |
| `run(ctx)` | 执行并逐条 `ctx.check()` |
| `teardown(ctx)` | 恢复现场（可选） |

### 判定的两条路径

**路径 A：判据驱动（推荐）** — config 里给该 CASE ID 配 `criteria.cases`，板端上报 `MEASURE` 事实行：

```json
"criteria": {
  "cases": {
    "MYCASE-001": [
      {"metric":"rssi_dbm","op":">","value":-80,"title":"信号 > -80 dBm"}
    ]
  }
}
```

框架逐条 `ctx.check()`，测量缺失或为 `null` 一律判 FAIL（不会误判通过）。

**路径 B：结果行判定（兼容旧脚本）** — 未配判据时，按板端汇总区行首
`name PASS|FAIL detail` 判定；过程行 `[PASS]` 与失败明细 `✗` 不参与。

### 成熟度

✅ 已实现且有单测（`tests/test_cases.py`、`tests/test_criteria.py`）。
⚠️ 类名与模块名仍带 `a2000_zhenyu_cob` 前缀，去品牌化中。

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

### 现有实现参考

`bst_a2000_zhenyu_cob_boardlib.py` 提供：

- `ssh_connect` / `exec_stream` / `exec_interactive` — SSH 与 PTY
- `SerialConsole` / `open_serial` — 串口
- `upload_tree` / `chmod_tree` — SFTP 部署
- `set_keepalive` — 长跑保活

关键点：**SSH 连接进程内复用**（`coblib.ensure_ssh` 带 15s 心跳），每条 case 只开新 exec channel。
适配者不必为每条 case 重新建连。

### 预检约定

- 需要独占串口的 case 必须声明 `preflight_ports`，让框架在开跑前检查占用。
- 连不上板子是**环境问题**，用例应 `ctx.skip()`，不是 FAIL。

### 成熟度

⚠️ 能力齐全，但尚未抽象成正式的 `Channel` 接口；当前是与 `boardlib` 具体函数耦合。
这是去品牌化阶段的首要任务。

---

## 契约 ③ 板端上报协议

### 结构化事实行（schema 1）

板端脚本 Tests **只上报事实，不做阈值判定**。每行格式：

```
MEASURE {"schema":1,"case":"WIFI-001","metrics":{"ap_count":4,"rssi_dbm":-73}}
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
harness_init "WIFI-001" "$@"

measure "pci_found=1" "ap_count=4" "rssi_dbm=-73"
# → MEASURE {"schema":1,"case":"WIFI-001","metrics":{"pci_found":1,"ap_count":4,"rssi_dbm":-73}}

res "pcie_wifi" PASS "采集完成：4 个 AP，最强 -73 dBm"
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
assets/test_script/
├── _lib/harness.sh              # 输出协议骨架（只管格式，不含测试逻辑）
└── cases/<CASE-ID>/run.sh       # 一条 case 一个目录，自包含
```

### 成熟度

✅ schema 1 已实现，WIFI-001 / BT-001 两条为样板，14 项单测覆盖。
⚠️ 其余 case 仍在用旧结果行路径；铺开是渐进的，见 ROADMAP。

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
