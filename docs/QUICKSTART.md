# 十分钟上手（目标流程）

本仓库当前是文档骨架，框架代码尚未发布。本文描述代码落地后的目标用法；
契约以 [CONTRACT.md](../CONTRACT.md) 为准。

## 0. 环境

- Python ≥ 3.11
- Windows / Linux / macOS
- 运行依赖以代码落地后的 `pyproject.toml` 为准

## 1. 不碰硬件，先自检（代码落地后）

```bash
python -m hwtestkit --selftest
python -m hwtestkit --list
python -m hwtestkit --plan
```

三步分别验证：框架链路、用例注册、批次编排。全部通过再接设备。

## 2. 看懂一条用例

```python
from hwtestkit import BaseCase, register

@register(
    id="DEMO-001",
    title="示例用例",
    tags=("demo", "smoke"),
    budget=30.0,
)
class DemoCase(BaseCase):
    order = 10
    SCRIPT = "cases/DEMO-001/run.sh"   # 可选：由板端脚本执行的用例才需要
```

`id` 是稳定标识，`tags` 用于点名，`SCRIPT` 指向一条 case 自己的板端脚本。
纯 Python 用例不需要 `SCRIPT`，直接在 `run(ctx)` 里采集并 `ctx.check()`。

## 3. 写自己的第一条 case（推荐路径）

### 3a. 判据驱动（新方式）

1. **板端**：在 `target_scripts/cases/<你的CASE-ID>/` 下写 `run.sh`：

   ```bash
   source "$(dirname "$0")/../_lib/harness.sh"
   harness_init "<你的CASE-ID>" "$@"

   measure "value=42" "count=4" "status=1"   # 只上报事实
   res "demo_result" PASS "采集完成"
   finish
   ```

   一条 case 一个目录，自包含测试逻辑，不依赖其他 case。

2. **主机**：写一个 `BaseCase` 子类，用 `@register` 声明 `id / title / tags / order`，
   并设置 `SCRIPT = "cases/<你的CASE-ID>/run.sh"`。

3. **config**：给该 CASE ID 配判据：

   ```json
   "criteria": { "cases": {
     "<你的CASE-ID>": [
       {"metric":"value","op":">=","value":1,"title":"采样值 >= 1"}
     ]
   }}
   ```

4. 跑自检与单测，确认用例被注册、顺序正确。

改阈值只改 config，不用改脚本、不用重传、不用重测。

### 3b. 结果行判定（兼容旧脚本）

不配 `criteria` 即可。板端 `res <selector> PASS|FAIL <detail>`，
主机按汇总区行首那一行判定。

## 4. 点名运行（代码落地后）

```bash
python -m hwtestkit --case DEMO-001   # 精确 id
python -m hwtestkit --case demo       # 按标签点一组
python -m hwtestkit --plan            # 按配置编排全批
```

## 5. 看结果

- 实时终端：ANSI 彩色状态（非 TTY 自动降级）
- 报告：运行目录下的 `summary.md`
- 历史：SQLite 结果库；GUI 为可选组件

## 常见坑

| 现象 | 原因 |
|---|---|
| `bad interpreter` | `.sh` 被检出成 CRLF；`.gitattributes` 已锁 LF |
| 连不上设备 | 用例会 SKIP 而非 FAIL；检查通道配置与连接 |
| 一条 case 红一片 | 确认已按"一 case 一目录"拆分，不再共用大脚本 |
| 有测量值却判 FAIL | 检查 schema/case 是否匹配；测量为 `null` 一律 FAIL |

契约细节见 [CONTRACT.md](../CONTRACT.md)；实现顺序见 [ROADMAP.md](ROADMAP.md)。
