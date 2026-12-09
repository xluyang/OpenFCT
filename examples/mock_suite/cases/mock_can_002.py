from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-CAN-002", title="CAN bus isolation", tags=("mock", "can", "isolation"))
class CanIsolationCase(CommandCase):
    order = 60

    def run(self, ctx) -> None:
        self.command(ctx, "CAN TX 0 0x555 0102")
        peer = self.command(ctx, "CAN RX 1")
        other = self.command(ctx, "CAN RX 2")
        ctx.check("paired bus receives frame", "0x555" in peer, peer)
        ctx.check("unrelated bus stays isolated", other.strip() == "EMPTY", other)
