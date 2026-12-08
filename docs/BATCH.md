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
`validate_config`。缺省时沿用 Session 的默认行为。

程序化使用：

```python
from openfct import load_batch, run_batch

steps = load_batch("batch.json")
result = run_batch(steps, no_pause=True)
print(result.status.value)
```

批次只做顺序编排；需要并发时给 SessionOptions 设置 `parallel` 与
`channel_factory`。
