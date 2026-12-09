from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-LED-001", title="LED control and readback", tags=("mock", "led", "gpio"))
class LedCase(CommandCase):
    order = 140

    def run(self, ctx) -> None:
        self.command(ctx, "LED WRITE 0 1")
        high = self.command(ctx, "LED READ 0")
        self.command(ctx, "LED WRITE 0 0")
        low = self.command(ctx, "LED READ 0")
        ctx.check("LED can turn on", "level=1" in high, high)
        ctx.check("LED can turn off", "level=0" in low, low)
