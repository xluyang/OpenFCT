from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-DIO-001", title="Digital I/O set and readback", tags=("mock", "gpio", "dio"))
class DioCase(CommandCase):
    order = 70

    def run(self, ctx) -> None:
        self.command(ctx, "DIO WRITE 0 1")
        high = self.command(ctx, "DIO READ 0")
        self.command(ctx, "DIO WRITE 0 0")
        low = self.command(ctx, "DIO READ 0")
        ctx.check("DIO high readback", "level=1" in high, high)
        ctx.check("DIO low readback", "level=0" in low, low)
