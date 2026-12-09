# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)
与 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.2.0b1] - 2026-12-10

第一个公开 Beta。核心编排已通过独立硬件项目的 SSH、UART 和 CAN 真机验证。

### Added

- `ContextFactory`：适配器可注入扩展的 `CaseContext`，无需修改模块全局绑定。
- `run.enabled_cases` / `run.disabled_cases` 运行级白名单和黑名单。
- `SessionOptions.preflight_abort`：整批中止或逐用例 SKIP 两种预检策略。
- `plan_batch()`：离线生成每一步真实 Case 和配置过滤结果。
- 批次步骤默认目录、配置、数据库、`use_db` 和预检策略。
- CLI 可配置默认路径、上下文工厂、预检范围和不可变批次报告目录。
- SSH known_hosts 支持；未知主机密钥默认拒绝，需显式 opt-in。
- 19 条硬件无关的通用 FCT mock 用例，覆盖电源、总线、无线、传感器、
  I/O、音频、网络、USB、RTC 和热管理。

### Changed

- 配置完全排除的批次步骤不再执行、写报告或污染整批状态。
- 任一 SKIP 不再被其他 PASS 掩盖为整批 PASS。
- Markdown 报告展示失败 check 的名称和实测证据。
- 并行执行正确识别 `Channel.open()` 返回 False。

### Fixed

- 批次备用配置此前只参与预过滤、没有进入真实 Session。
- 批次 token 前缀猜测与 `--case` 的标签语义不一致。
- 未知配置过滤规则此前会静默失效。

## [0.1.0] - 2026-12-09

首个可交付版本。

### Added

- 用例注册表、Runner、Session 编排与四级状态（PASS/FAIL/ERROR/SKIP）。
- 判据引擎（MEASURE schema 1）+ 配置预检。
- 结构化事件契约（run_start / case_start / check / log / case_end / run_end）。
- 环境预检 `BaseCase.preflight`，环境不成立与测试失败分开计数。
- Channel 四动作契约 + `recv_until` 分帧读取。
- `MockChannel` / `NullChannel` / `SshChannel` / `SerialChannel` 参考实现。
- 板端 `harness.sh` 参考实现（含 `on_exit` 清理钩子）。
- 批次编排（batch.steps）与并行执行（资源锁调度）。
- JUnit XML / TAP 导出，Markdown 报告，SQLite 三级结果库。
- 发布工程：可选依赖、ruff/mypy/coverage 配置、CI 工作流。
