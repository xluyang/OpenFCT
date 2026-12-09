from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-PWR-001", title="Power rails and current", tags=("mock", "power"))
class PowerCase(CommandCase):
    order = 10

    def run(self, ctx) -> None:
        self.command(ctx, "POWER READ")
