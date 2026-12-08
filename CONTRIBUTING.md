# 如何贡献

谢谢你的关注。本项目早期，规则不复杂，但有几条是硬的。

## 先读什么

1. [CONTRACT.md](CONTRACT.md) — 三条对外契约。**改契约必须先提 issue**。
2. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — 分层与取舍。
3. [docs/ROADMAP.md](docs/ROADMAP.md) — 哪些事在做，别撞车。

## 开发环境

核心框架已实现，以下命令可以直接运行：

```bash
python -m pip install -e ".[dev]"    # 含 ruff / mypy / coverage / build
python -m unittest discover -s tests
python -m openfct.cli --selftest    # 框架自检，不碰硬件
python -m ruff check openfct tests
python -m mypy openfct
python -m coverage run -m unittest discover -s tests && python -m coverage report --fail-under=85
python -m build
```

仓库不绑定任何特定硬件。示例和单测应使用虚拟设备或模拟通道；
没有真实硬件也能开发和跑测试。

## 提交前检查

- [ ] `python -m unittest discover -s tests` 全过
- [ ] 新增逻辑有对应单测（`tests/test_*.py`）
- [ ] 板端脚本改过则 `bash -n` 通过
- [ ] `.sh` 保持 LF（`.gitattributes` 已锁，别绕过）
- [ ] 改了契约 → issue 讨论过、`CONTRACT.md` 更新、版本/日期标注
- [ ] 没有提交凭据、设备私有数据或运行产物（`.gitignore` 已覆盖）

## 提交规范

```
<类型>: <简述>

类型：feat / fix / docs / test / refactor / chore
```

例：`feat: 为判据引擎增加 contains 操作符`

## 尤其欢迎

1. **第二套硬件适配** — 这是验证抽象是否成立的关键证据，见 ROADMAP 阶段 3。
2. **契约评审** — 现在接口还在收敛，早期 feedback 价值最大。
3. **踩坑记录** — 硬件测试的隐性成本都在坑里；写进 docs 比写进代码更有用。

## 不要做的事

- 不要提"支持所有场景"的大而全 PR；本项目有主张，不做万能引擎。
- 不要绕过 `CONTRACT.md` 直接改接口。
- 不要把具体项目的 CASE ID、阈值、板型、私有命令或凭据写进仓库；
  示例一律用通用名称（如 `DEMO-001`）。
- 不要提交 `reports/`、本地覆盖配置等运行产物。

## 行为准则

参与即表示同意 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

## 许可证

提交即表示你同意自己的贡献以 [MIT](LICENSE) 许可发布。
