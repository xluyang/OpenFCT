# 十分钟上手

框架内核已实现；示例用虚拟数据，不碰真实硬件。契约以 [CONTRACT.md](../CONTRACT.md) 为准。

## 0. 环境

- Python ≥ 3.11
- 无第三方运行依赖；标准库就能跑全部单测与自检
- `python -m pip install -e .` 可选，用于装出 `openfct` 命令（下例用模块方式调用）

## 1. 不碰硬件，先自检

```bash
python -m unittest discover -s tests
python -m openfct.cli --selftest
python -m openfct.cli --cases-dir examples/cases --list
python -m openfct.cli --cases-dir examples/cases --plan
python -m examples.mock_suite.run --batch
```

以上分别验证：单测、框架链路、用例注册、计划和 19 条通用 FCT mock 用例。
全部通过再接设备。

更多覆盖通道收发、MEASURE 判据、失败路径和自定义 Channel 注入的可运行示例，
见 [适配教程](ADAPTER_GUIDE.md) 和 [通用 mock 用例集](../examples/mock_suite/README.md)。

## 2. 看懂一条用例

`examples/cases/demo_001.py`：

```python
from openfct import BaseCase, Param, register

@register(
    id="DEMO-001",
    title="示例：配置值校验",
    tags=("demo", "smoke"),
    budget=1.0,
)
class DemoCase(BaseCase):
    order = 10
    params_schema = {"value": Param(int, minimum=1)}

    def run(self, ctx) -> None:
        value = ctx.params["value"]
        ctx.check("示例值 >= 1", value >= 1, f"value={value}")
```

`id` 是稳定标识，`tags` 用于点名，`order` 决定默认执行顺序。
判定一律走 `ctx.check()`，用例不自己写死 PASS。

## 3. 写自己的第一条 case

1. 在用例目录新建 `my_case.py`（下划线开头的文件会被当作模板跳过）。
2. 用 `@register(id="MY-001", title=..., tags=(...))` 声明一条用例。
3. 有专属参数时用 `params_schema` 声明，配置放 `cases.MY-001.params`；
   用例里从 `ctx.params` 取值。详见 [CONFIG_CONTRACT.md](CONFIG_CONTRACT.md)。
4. 在 `run(ctx)` 里采集事实并逐条 `ctx.check()`；前置条件不满足就 `ctx.skip()`。
   需要整批开跑前检查的环境（串口被占、设备不在线）用类级
   `preflight(cfg)` 声明，返回问题列表；预检不过整批不跑、不算 FAIL。
5. 需要设备时实现自己的 `Channel`（`open/send/recv/close`），通过
   `Runner(channel, cfg)` 注入；不需要设备的用例用默认 `NullChannel` 即可。
6. 跑单测和 `--list`，确认用例被注册；`--plan` 会顺带校验参数配置。

判据驱动的用法：把阈值写进 config 的 `criteria.cases.<CASE ID>`，
板端上报 `MEASURE` 事实行，框架用 `apply_criteria()` 逐条 `ctx.check()`。
改阈值只改 config，不用改脚本、不用重传、不用重测。

## 4. 点名运行

```bash
python -m openfct.cli --cases-dir my_cases --case MY-001
python -m openfct.cli --cases-dir my_cases --case smoke   # 按标签点一组
python -m openfct.cli --cases-dir my_cases --all          # 全跑
python -m openfct.cli --cases-dir my_cases --plan         # 只看计划
```

`--case` 支持精确 id → 标签 → id 前缀三级匹配，可重复传入。
`--stop-on-fail` 让首条失败后提前停止；默认失败局部化，继续跑完其余用例。

## 5. 看结果

- 实时终端：每条用例一行摘要（`--verbose` 展开每条 check）
- Markdown 报告：`--report report.md`
- CI 导出：`--junit results.xml` / `--tap results.tap`
- SQLite 结果库：默认 `results.db`，`--db` 改路径，`--no-db` 关闭
  粒度为 run / case / check 三级，完整交互记录以 JSON 存在 case 行里

多步批次用 `--batch batch.json`（步骤定义见 [BATCH.md](BATCH.md)）；
单批内需要并发时用 `--parallel N`，并为每个通道提供工厂。

做 GUI 或 CI 时不要解析上面的终端输出：订阅 `Session` 的结构化事件
（`run_start / case_start / check / case_end / run_end`），字段契约见
[EVENTS.md](EVENTS.md)。

## 常见坑

| 现象 | 原因 |
|---|---|
| `--list` 看不到用例 | 目录传错，或文件名以下划线开头；模板不会被加载 |
| 连不上设备 | 用例应 SKIP 而非 FAIL；检查自己的 Channel 实现 |
| 一条 case 红一片 | 确认没有用大脚本 `--only` 分发，一 case 一目录 |
| 有测量值却判 FAIL | 检查 schema/case 是否匹配；测量为 `null` 一律 FAIL |
| 收到的数据只有半行 | 设备输出会分片，用 `ctx.recv_until()` 读到完整行再处理 |
| 临时目录删不掉 | SQLite 连接未关闭；框架内已用 `_connection()` 显式关闭 |

契约细节见 [CONTRACT.md](../CONTRACT.md)；实现顺序见 [ROADMAP.md](ROADMAP.md)。
