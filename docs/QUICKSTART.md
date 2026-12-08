# 十分钟上手

本仓库当前同时包含框架与 A2000 参考实现（尚未物理分离）。下面的命令在**仓库根目录**执行。

## 0. 环境

- Python ≥ 3.11
- Windows（本工程验证环境）或 Linux
- 依赖：`pyserial`、`paramiko`；GUI 另需 `PySide6`

```bash
py -m pip install -r requirements.txt
```

两个运行时依赖都是**延迟导入**的：没装也能跑 `--list / --plan / --selftest`，
只有真的碰到对应通道时才报"缺少 xxx"。

## 1. 不碰硬件，先自检

```bash
py run_suite.py --selftest
py run_suite.py --list
py run_all.py --plan
```

三步分别验证：框架链路、用例注册、批次编排。全部通过再接板子。

## 2. 看懂一条用例

打开 `cases/spif_001_flash.py`：

```python
@register(
    id="SPIF-001",
    title="SPI NOR Flash 通路",
    tags=("spi", "flash", "periph"),
    budget=30.0,
)
class SpiFlash(Part1Case):
    order = 10
    SELECTOR = "spi_flash"
    SCRIPT = "cases/SPIF-001/run.sh"
    CHECK = "SPI NOR Flash 可读"
```

板端对应 `assets/test_script/cases/SPIF-001/run.sh`：一条 case 一个目录，
自包含测试逻辑，不依赖其他 case。

## 3. 写自己的第一条 case（推荐路径）

### 3a. 判据驱动（新方式）

1. **板端**：复制 `assets/test_script/cases/WIFI-001/` 到 `<你的CASE-ID>/`，改 `run.sh`：

   ```bash
   source "$(dirname "$0")/../_lib/harness.sh"
   harness_init "<你的CASE-ID>" "$@"

   measure "raw_x=2100" "raw_y=-110" "ok=1"     # 只上报事实
   res "my_selector" PASS "采集完成"
   finish
   ```

2. **主机**：复制 `cases/wifi_001_pcie.py`，改 `id / title / tags / order /
   SELECTOR / CHECK / SCRIPT`。`SCRIPT` 必须写成 `cases/<CASE-ID>/run.sh`
   （框架从这里推导 CASE ID）。

3. **config**：在 `bst_a2000_zhenyu_cob_config.json` 加判据：

   ```json
   "criteria": { "cases": {
     "<你的CASE-ID>": [
       {"metric":"raw_x","op":">","value":1000,"title":"X 轴 > 1000"}
     ]
   }}
   ```

4. 更新 `tests/test_cases.py` 的 `EXPECTED_ORDER`，跑 `python -m unittest discover -s tests`。

改阈值只改 config，不用改脚本、不用重传、不用重测。

### 3b. 结果行判定（兼容旧脚本）

不配 `criteria` 即可。板端 `res <selector> PASS|FAIL <detail>`，
主机按汇总区行首那一行判定。见 `cases/spif_001_flash.py`。

## 4. 点名运行

```bash
py run_suite.py --case <你的CASE-ID>
py run_suite.py --case periph        # 按标签点一组
py run_all.py                        # 按 config.batch.steps 全批跑
```

## 5. 看结果

- 实时终端：ANSI 彩色状态（非 TTY 自动降级）
- 报告：`reports/<时间戳>_<批次>/summary.md`
- 历史：SQLite `logs/results.db`，GUI 用 `py ui/main.py`

## 常见坑

| 现象 | 原因 |
|---|---|
| `No workbook open` | 表格编辑器句柄问题，与本框架无关；用 openpyxl 直读磁盘 |
| `bad interpreter` | `.sh` 被检出成 CRLF；`.gitattributes` 已锁 LF |
| 连不上板子 | 用例会 SKIP 而非 FAIL；检查 `net.auto_init` 与网线 |
| 一条 case 红一片 | 确认已按"一 case 一目录"拆分，不再共用大脚本 |
| 有测量值却判 FAIL | 检查 schema/case 是否匹配；测量为 `null` 一律 FAIL |

> 注：本仓库当前为文档骨架，上面的命令需等代码迁入后才能运行。
契约细节见 [CONTRACT.md](../CONTRACT.md)；迁移计划见 [ROADMAP.md](ROADMAP.md)。
