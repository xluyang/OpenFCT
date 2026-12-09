# 适配自己的测试与设备

本文用合成设备演示完整接入流程，不包含任何真实硬件信息。正式接口语义以
[CONTRACT.md](../CONTRACT.md) 为准。建议先跑完这些例子，再把私有硬件代码放进
自己的项目仓库。

## 1. 先跑 mock demo

在仓库根目录执行：

```bash
python -m unittest discover -s tests
python -m openfct.cli --selftest
python -m openfct.cli --cases-dir examples/cases --list
python -m openfct.cli --cases-dir examples/cases --plan \
    --config examples/config.json
```

以下命令演示不同路径：

```bash
# 纯配置 case：不需要设备
python -m openfct.cli --cases-dir examples/cases --case DEMO-001 \
    --config examples/config.json --no-db

# 通道收发：MockChannel 返回 PONG
python -m openfct.cli --cases-dir examples/cases --case DEMO-002 \
    --config examples/config.json --mock PONG --no-db

# MEASURE + 主机判据：预期 value=42 满足 >= 40
python -m openfct.cli --cases-dir examples/cases --case DEMO-003 \
    --config examples/config.json \
    --mock 'MEASURE {"schema":1,"case":"DEMO-003","metrics":{"value":42}}' \
    --no-db

# 同一判据的失败路径：value=12 不满足 >= 40，退出码为 1
python -m openfct.cli --cases-dir examples/cases --case DEMO-003 \
    --config examples/config.json \
    --mock 'MEASURE {"schema":1,"case":"DEMO-003","metrics":{"value":12}}' \
    --no-db

# 一次跑全部 demo；按顺序提供两个需要读取的模拟回复
python -m openfct.cli --cases-dir examples/cases --all \
    --config examples/config.json --mock PONG \
    --mock 'MEASURE {"schema":1,"case":"DEMO-003","metrics":{"value":42}}' \
    --no-db
```

对应关系：`DEMO-001` 演示 case 参数和 `ctx.check()`；`DEMO-002` 演示通道收发；
`DEMO-003` 演示设备只上报事实、主机按 config 判定。

注意：上面 `--mock` 示例里的 MEASURE 串没有换行符，因此 `recv_until` 会等到
超时后返回已收到的部分——这正好演示了“无换行时返回部分数据”的语义。真实设备
按行输出时末尾带换行，读取会立即返回完整行。

## 2. 写一条自己的 case

在自己的 case 目录新建 Python 文件：

```python
from openfct import BaseCase, Param, register


@register(id="MY-001", title="采样范围检查", tags=("smoke",))
class SamplingCase(BaseCase):
    params_schema = {
        "minimum": Param(float, minimum=0),
    }

    def run(self, ctx) -> None:
        ctx.send("READ_SAMPLE")
        raw = ctx.recv_until(timeout=3.0).strip()
        try:
            value = float(raw)
        except ValueError:
            ctx.check("收到数字采样值", False, f"设备返回: {raw!r}")
            return
        ctx.check(
            "采样值不低于下限",
            value >= ctx.params["minimum"],
            f"value={value}, minimum={ctx.params['minimum']}",
        )
```

配置示例：

```json
{
  "cases": {
    "MY-001": { "params": { "minimum": 3.5 } }
  }
}
```

运行前先预检，再点名运行：

```bash
python -m openfct.cli --cases-dir my_cases --case MY-001 \
    --config my_config.json --plan
python -m openfct.cli --cases-dir my_cases --case MY-001 \
    --config my_config.json
```

每条 case 应记录可解释的 `ctx.check()`；环境前置条件不满足时调用
`ctx.skip("原因")`。资源恢复放在 `teardown(ctx)`，并确保它在失败时也能安全执行。

## 3. 实现并注入 Channel

`Channel` 负责主机与设备之间的 I/O，不负责业务判定。适配器需要实现
`open()`、`send()`、`recv(timeout)`、`close()`；关闭应可重复调用。真实协议的
串口、网络或厂商命令只放在自己的适配器中。

仓库里已有 `SshChannel` 参考适配器（可选依赖 paramiko）：

```python
from openfct import SshChannel, Session, SessionOptions

channel = SshChannel("192.0.2.10", user="root", password="example-only")
session = Session(SessionOptions(...), channel=channel)
```

它按行执行 `send()` 里的命令、`recv()` 取回全部输出，`recv_until()` 同样可用。
默认加载系统 known_hosts 并拒绝未知主机密钥。受控实验环境可以显式设置
`allow_unknown_host_key=True`，生产环境应使用固定的 known_hosts 或主机指纹。

串口用 `SerialChannel`（可选依赖 pyserial），后台线程收字节、按流语义读写：

```python
from openfct import SerialChannel, Session, SessionOptions

channel = SerialChannel("COM3", baud=115200)
session = Session(SessionOptions(...), channel=channel)
```

设备按行输出时，不要假设一次 `recv()` 就是完整一行——串口和网络数据经常分片
到达。框架在四个动作之上提供了 `ctx.recv_until(terminator="\n", timeout=3.0)`，
它会持续读取直到凑出完整行（`MEASURE` 行、命令响应都适用），行尾之后的残余
数据会自动保留给下一次读取。超时返回已收到的部分，由 case 决定如何处理。

CLI 的 `--mock` 用于预设回复；当前 CLI 没有通用的自定义 Channel 插件加载参数。
接入自己的适配器时，可从 Python 创建 `Session` 并注入 Channel：

```python
from pathlib import Path
from openfct import Session, SessionOptions
from my_adapter import MyChannel

opts = SessionOptions(
    case_dirs=[Path("my_cases")],
    case_tokens=["MY-001"],
    config_path=Path("my_config.json"),
    db_path=Path("private-results.db"),
)
session = Session(opts, channel=MyChannel(...))
plan = session.prepare()
if not plan.ok:
    raise SystemExit("准备失败：" + "; ".join(plan.errors))
result = session.run()
raise SystemExit(0 if result.status.value == "PASS" else 1)
```

可运行的注入示例见 [`examples/run_with_custom_channel.py`](../examples/run_with_custom_channel.py)，
它用内存里的 `LoopbackChannel` 跑 `DEMO-002`，不连接真实设备。仓库根目录执行
`python -m examples.run_with_custom_channel` 即可运行。

需要并发时，给 SessionOptions 设置 `parallel > 1` 并提供 `channel_factory`
（每条用例一个通道）；用例声明的资源锁会保证互斥。整批步骤的顺序编排见
[BATCH.md](BATCH.md)。

## 4. 用 MEASURE 配置判据

若设备输出结构化事实行，case 只需读取并保留设备输出；Session 会把 transcript
交给判据引擎：

```text
MEASURE {"schema":1,"case":"MY-001","metrics":{"sample":4.2}}
```

配置中增加：

```json
{
  "criteria": {
    "cases": {
      "MY-001": [
        {"metric":"sample","op":">=","value":3.5,"title":"采样达标"}
      ]
    }
  }
}
```

判据路径会把每条规则转成独立 check。测量缺失或为 `null` 不会默认为通过。
如 case 自己已经用 `ctx.check()` 完成判定，就不需要再为同一项重复配置 criterion。

## 5. 私有硬件项目的仓库边界

建议把真实 Channel、case、板端脚本、设备命令、阈值、凭据和运行产物放在独立的
私有仓库。OpenFCT 公共仓库只保留通用框架、合成 demo 和脱敏测试。公开前检查
提交差异、测试 fixture、transcript、日志、报告、SQLite 数据库及 Git 历史；
`.gitignore` 不能移除已经提交过的敏感信息。
