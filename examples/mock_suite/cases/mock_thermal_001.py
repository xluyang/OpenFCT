from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-THERMAL-001", title="Thermal and fan metrics", tags=("mock", "thermal", "fan"))
class ThermalCase(CommandCase):
    order = 190

    def run(self, ctx) -> None:
        self.command(ctx, "THERMAL READ")
