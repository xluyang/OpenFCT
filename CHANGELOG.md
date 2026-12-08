# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)
与 [语义化版本](https://semver.org/lang/zh-CN/)。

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
