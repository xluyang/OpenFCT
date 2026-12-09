# 批次编排

一份 JSON 描述若干步骤，每步一次独立的 Session 执行。步骤之间互相
独立：选例、报告、落库各自分开，某一步失败不影响后续步骤。

```json
{
  "steps": [
    {
      "label": "外设",
      "case_dirs": ["cases"],
      "cases": ["spi", "canfd"],
      "report": "reports/01-periph.md"
    },
    {
      "label": "网络",
      "cases": ["wifi", "bt"],
      "stop_on_fail": true
    },
    {
      "label": "人工项",
      "cases": ["level"],
      "include_human": true,
      "pause": true
    }
  ]
}
```

运行：

```bash
python -m openfct.cli --batch batch.json --no-pause
```

步骤字段：`label`、`case_dirs`、`cases`（id/标签/前缀）、`all`、
`include_human`、`include_disabled`、`stop_on_fail`、`pause`、
`config`、`db`、`report`、`junit`、`tap`、`mock`、`use_db`、
`validate_config`。`case_dirs`、`config`、`db` 和 `use_db` 缺省时沿用
CLI 或程序调用传入的默认值。

配置被 `run.enabled_cases` / `run.disabled_cases` 完全排除的步骤会标记为
`excluded`：不执行、不写步骤报告，也不参与整批状态聚合。`plan_batch()`
可以离线生成每一步的真实 Case 和配置过滤结果。

程序化使用：

```python
from pathlib import Path

from openfct import load_batch, plan_batch, run_batch

steps = load_batch("batch.json")
for step, plan in plan_batch(steps, case_dirs=[Path("cases")]):
    print(step.label, [cls.id for cls in plan.cases], plan.skipped)
result = run_batch(steps, no_pause=True)
print(result.status.value)
```

批次只做顺序编排；需要并发时给 SessionOptions 设置 `parallel` 与
`channel_factory`。
