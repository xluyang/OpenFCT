"""通过 Session 注入自定义 Channel 的最小可运行示例。

运行：python -m examples.run_with_custom_channel
"""

from pathlib import Path

from openfct import Channel, Session, SessionOptions, Status


class LoopbackChannel(Channel):
    """用内存响应模拟设备；真实适配器可替换此类的 I/O 实现。"""

    def __init__(self) -> None:
        self.is_open = False
        self.last_command = ""

    def open(self) -> None:
        self.is_open = True

    def send(self, data: str) -> None:
        if not self.is_open:
            raise RuntimeError("channel 尚未打开")
        self.last_command = data

    def recv(self, timeout: float = 1.0) -> str:
        if not self.is_open:
            raise RuntimeError("channel 尚未打开")
        if self.last_command == "PING":
            return "PONG"
        return ""

    def close(self) -> None:
        self.is_open = False


ROOT = Path(__file__).resolve().parents[1]
options = SessionOptions(
    case_dirs=[ROOT / "examples" / "cases"],
    case_tokens=["DEMO-002"],
    config_path=ROOT / "examples" / "config.json",
    use_db=False,
)
session = Session(options, channel=LoopbackChannel())
plan = session.prepare()
if not plan.ok:
    raise SystemExit("准备失败：" + "; ".join(plan.errors))

result = session.run()
print(session.render_text())
raise SystemExit(0 if result.status is Status.PASS else 1)
