# 安全策略

## 上报漏洞

发现安全问题时请不要公开细节，通过 GitHub Security Advisory
(Security > Report a vulnerability) 或邮件联系维护者。我们会在确认后
评估影响并发布修复版本。

## 需要理解的风险边界

- openfct 的用例是 Python 代码，框架按设计会加载并执行它们。请只运行
  你信任的用例仓库，生产环境应自行做代码评审。
- `SshChannel` 默认加载系统 known_hosts 并拒绝未知主机密钥。只有在受控环境中
  显式设置 `allow_unknown_host_key=True` 才会使用 AutoAddPolicy。
- 本地覆盖文件（`*.local.json`）可存放凭据，已在 `.gitignore` 排除；
  请确认它不会进入版本库或分发物。
- 板端脚本通过通道上传执行，通道本身的安全（SSH 认证、串口物理访问）
  由适配者负责。
