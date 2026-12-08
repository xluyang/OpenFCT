# 路线图

状态说明：✅ 已完成 · 🚧 进行中 · ⬜ 计划中

## 阶段 0：契约定稿

- ✅ 三条对外契约草案（Case 插件 / Channel 适配器 / 上报协议）
- ✅ 文档骨架、许可证、贡献规范、行为准则

## 阶段 1：核心框架实现

- ✅ 用例注册表、`BaseCase`、`CaseContext`、`ctx.check()`
- ✅ 执行器：选例、排序、批次编排、失败局部化、`stop_on_fail`
- ✅ 判据引擎（schema 1）+ 配置预检 + 单测，经 `Session` 自动接入执行流程
- ✅ `preflight` 环境预检 + 结构化事件契约（[EVENTS.md](EVENTS.md)）
- ✅ 日志、报告、SQLite 结果落库（run / case / check 三级）
- ✅ CLI：`--list / --plan / --case / --selftest / --report / --db / --junit / --tap / --batch / --parallel`
- ✅ `Session` 编排层：prepare/run 分离、同步事件、退出码分类（0/1/2）
- ✅ 99 项单测 + 13 项框架自检，全部离线通过

## 阶段 2：参考适配示例（不绑定具体硬件）

- ✅ 虚拟数据示例 `DEMO-001` + 模拟通道 `MockChannel`
- ✅ `SshChannel` 参考适配器 + 假 SSH 离线单测（paramiko 可选依赖）
- ✅ `SerialChannel` 参考适配器 + 假串口离线单测（pyserial 可选依赖）
- ✅ `examples/target_scripts/_lib/harness.sh` 板端参考实现（含 `on_exit` 清理钩子）
- ✅ config 参数 schema 声明 + 开跑前校验器（见 [CONFIG_CONTRACT.md](CONFIG_CONTRACT.md)）
- ✅ 配置中凭据使用本地覆盖文件，主配置只留占位符

## 阶段 3：第二套硬件验证（抽象成立的唯一证据）

- ⬜ 用一套与示例不同的硬件写第二个适配
- ⬜ 目标：不改框架核心，只写 `cases/` + 通道适配器 + 配置，跑出第一条 PASS
- ⬜ 记录适配工作量（小时数）——这是框架价值最诚实的度量
- ⬜ 如果第二套硬件逼着改核心，说明抽象还没到位，回到阶段 1

## 阶段 4：健壮性

- ✅ `harness` 用 `trap EXIT` 强制恢复现场（`on_exit` 注册，后注册先执行）
- ⬜ 超时归因：区分脚本内部 timeout 与主机 timeout（依赖板端协议约定，v1 不做）
- ✅ 互不抢资源的 case 并行调度（`SessionOptions.parallel` + 资源锁）

## 阶段 5：生态

- ✅ hello-world 模板（`examples/hello_world`，10 分钟上手）
- ✅ 标准结果格式导出（JUnit XML / TAP）供 CI 消费
- ⬜ 多设备调度 / 云报告（独立仓库，不进核心）

## 优先级原则

1. **在具体硬件上投产前，仍建议做一次实机适配验证**：目前抽象经 SSH/串口
   两套参考适配器离线验证成立，但板端 busybox、时序与驱动差异只有实机能证明。
2. 不做 DSL，不做万能配置引擎——Python 就够表达用例。
3. 每个契约变更走 [CONTRACT.md](../CONTRACT.md) 的流程，先 issue 讨论。
4. 仓库内容保持通用：不写死具体板型、CASE ID、阈值、私有命令或凭据。
