from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-CAN-001", title="CAN pair bidirectional traffic", tags=("mock", "can", "bus"))
class CanPairCase(CommandCase):
    order = 50

    def run(self, ctx) -> None:
        self.command(ctx, "CAN CLEAR")
        self.command(ctx, "CAN TX 0 0x123 0102030405060708")
        to_one = self.command(ctx, "CAN RX 1")
        self.command(ctx, "CAN TX 1 0x321 11121314")
        to_zero = self.command(ctx, "CAN RX 0")
        ctx.check(
            "CAN pair receives both directions",
            "0x123" in to_one and "0x321" in to_zero,
            to_one + to_zero,
        )
