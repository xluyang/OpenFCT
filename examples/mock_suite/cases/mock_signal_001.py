from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-SIGNAL-001", title="Digital signal edge detection", tags=("mock", "signal", "gpio"))
class SignalCase(CommandCase):
    order = 150

    def run(self, ctx) -> None:
        levels = []
        for _ in range(4):
            response = self.command(ctx, "SIGNAL READ")
            levels.append(response.rsplit("=", 1)[1].strip())
        ctx.check("Signal alternates", levels == ["0", "1", "0", "1"], ",".join(levels))
