# 事件契约

GUI、CI 与报表不要解析终端输出——终端格式随时可能为可读性调整。
入口方通过 `Session.on(event, fn)` 订阅结构化事件，这是稳定的接入面。

## 事件清单

| 事件 | 时机 | 主要字段 |
|---|---|---|
| `run_start` | 一批开始（预检之前） | `case_ids: list[str]`、`count`、`stop_on_fail` |
| `case_start` | 每条用例开始（配置校验之前） | `case_id`、`title` |
| `check` | 每次 `ctx.check()` | `case_id`、`name`、`ok`、`detail` |
| `log` | 每次 `ctx.log()` | `case_id`、`message` |
| `case_end` | 每条用例结束（含被配置校验拒绝的用例） | `case_id`、`status`、`passed`、`total`、`duration`、`error` |
| `run_end` | 一批结束（成功 / 失败 / 预检中止 / 中断都会发射） | `status`、`count`、`run_id`、`duration`、`error`、`interrupted`；预检中止时另有 `aborted="preflight"` |

## 顺序保证

`run_start` 先于所有 `case_start`；每条用例的事件按
`case_start → (check/log)* → case_end` 排列；`run_end` 最后且恰好一次。
`stop_on_fail` 提前停止时，未执行的用例不会出现任何 case 事件。

## 使用示例

```python
from openfct import Session, SessionOptions

session = Session(SessionOptions(...))
session.on("case_end", lambda _event, data: update_ui(data["status"], data["passed"], data["total"]))
result = session.run()
```

## 可靠性约定

- 监听器抛出的异常会被隔离记录在 `session.listener_errors`，不改变执行语义。
- 事件数据是 `dict`，新字段只增不删；消费方按名字取值并给缺省值。
- 不要把事件当作调用框架的接口：事件只能观察，不能改变批次。
