from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-UART-001", title="UART or RS485 loopback", tags=("mock", "uart", "rs485"))
class UartLoopbackCase(CommandCase):
    order = 80

    def run(self, ctx) -> None:
        text = "embedded-loopback"
        response = self.command(ctx, f"UART LOOP {text}")
        ctx.check("UART payload echoed", f"echo={text}" in response, response)
