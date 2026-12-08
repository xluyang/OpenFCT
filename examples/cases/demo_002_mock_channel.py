"""演示用例：通过框架通道发送命令并检查设备响应。"""

from openfct import BaseCase, register


@register(
    id="DEMO-002",
    title="示例：模拟通道往返",
    tags=("demo", "transport"),
)
class MockChannelCase(BaseCase):
    order = 20

    def run(self, ctx) -> None:
        ctx.send("PING")
        response = ctx.recv(timeout=1.0).strip()
        ctx.check("设备响应 PONG", response == "PONG", f"response={response!r}")
