# 配置契约

框架只统一**归属、命名和校验**，不统一测试步骤的形态。步骤是行为，由 case 自己的 Python 代码实现；配置里放的是数据。

## 三类配置

| 类别 | 归属 | 谁来解释 |
|---|---|---|
| 全局环境 | 适配者自定义的顶层段（连接、路径、板型等） | 通道适配器 / case 自己 |
| 判据 | `criteria.cases.<CASE ID>` | 框架判据引擎统一解释 |
| case 专属参数 | `cases.<CASE ID>.params` | case 声明 schema，框架校验 |

判据之所以能统一，是因为它是"事实 → 结论"的固定关系（`metric / op / value`）。
步骤参数不能统一，因为不同硬件要的东西根本没有共同字段——强行抽成
`steps: [{name, value}]` 只会丢掉类型和校验，最后变成一个难维护的 DSL。

## case 专属参数

默认路径是 `cases.<CASE-ID>.params`。case 通过 `params_schema` 声明需要哪些键：

```python
from openfct import BaseCase, Param, register

@register(id="DEMO-001", title="示例用例", tags=("demo",))
class DemoCase(BaseCase):
    params_schema = {
        "value": Param(int, minimum=1, description="采样下限"),
        "mode": Param(str, choices=("fast", "slow"), default="fast", required=False),
    }

    def run(self, ctx) -> None:
        ctx.check("采样值达标", ctx.params["value"] >= 1,
                  f"value={ctx.params['value']}")
```

对应配置：

```json
{
  "cases": {
    "DEMO-001": {
      "params": { "value": 42 }
    }
  }
}
```

`ctx.params` 是校验通过后、已填入默认值的参数字典。case 不需要自己去 `cfg` 里翻键。

### Param 字段

| 字段 | 含义 |
|---|---|
| `type` | 期望类型；`bool` 与 `int` 严格区分，`float` 接受整数 |
| `required` | 是否必填；有 `default` 时缺值不算错误 |
| `default` | 缺省值 |
| `choices` | 允许的取值集合 |
| `minimum` / `maximum` | 数值上下限（含边界） |
| `description` | 说明，便于生成模板和文档 |

简写也支持：直接写类型，例如 `"value": int` 等价于 `Param(int)`。

### 兼容已有配置段

不想迁移的 case 可以声明 `config_section` 指向原来的顶层段：

```python
class LegacyCase(BaseCase):
    config_section = "my_existing_section"
    params_schema = {"value": int}
```

这样校验器认旧路径，case 代码照旧读 `ctx.cfg`。迁移可以一条一条来。

## 校验时机

- `python -m openfct.cli --plan`：批量校验被计划的 case，错误与资源锁冲突一起打印，退出码 2。
  同时预检 `criteria.cases` 的判据结构（`metric`、`op`、`value`），未知运算符、缺字段、
  布尔判据类型问题都会在开跑前报出。
- 实际运行前：CLI 再校验一次，有错误直接返回 2，不启动任何用例。
- `Runner.run_one()`：默认也会校验；声明了 schema 的 case 配置不合法时记 ERROR，不执行 `run()`。
  不需要时用 `Runner(validate_config=False)` 关闭。

错误格式：

```text
[!] DEMO-001 配置错误: cases.DEMO-001.params.value: 期望 int，实际 str
[!] DEMO-001 配置错误: cases.DEMO-001.params.limit: 未在 params_schema 中声明（拼写错误？）
```

下划线开头的键（如 `_note`）不参与未知键检查，方便在配置里写说明。

## 迁移建议

1. 先把现有 case 的专属参数用 `config_section` 接入校验器，不改配置、不改行为。
2. 确认无误后，再逐条把参数搬进 `cases.<ID>.params`，删掉 `config_section`。
3. 判据继续放 `criteria.cases`，不要搬进 params。

## 运行级过滤

`run.enabled_cases` 是白名单，`run.disabled_cases` 是黑名单；留空表示不过滤。
规则语法与 `--case` 一致，支持 CASE ID、标签和 ID 前缀。每条规则必须至少
匹配一个已注册用例，否则 `Session.prepare()` 会在计划阶段报告配置错误。

配置完全排除的结果会记录在 `Plan.skipped`，不会混入测试 FAIL。是否把
“请求的用例全部被禁用”视为 CLI 错误，由入口层决定；OpenFCT CLI 返回 2。

## 预检范围

`SessionOptions.preflight_abort` 控制 `BaseCase.preflight()` 失败时的影响范围：

- `True`（默认）：任一预检失败时整批不执行。
- `False`：只把受影响的用例记为 SKIP，其他独立资源上的用例继续执行。

## 批次默认值

`run_batch()` / `run_batch_file()` 接受 `case_dirs`、`config_path`、
`db_path`、`use_db` 和 `preflight_abort` 作为步骤默认值。单步显式字段优先。

## 明确不做的事

- 不定义统一的 `steps` 数组，不写步骤解释器。
- 不让 JSON 代替 Python 表达测试行为。
- 不把板型、具体 CASE ID、阈值、私有命令写进框架仓库。
