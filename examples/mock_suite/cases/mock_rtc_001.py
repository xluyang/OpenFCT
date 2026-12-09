from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-RTC-001", title="RTC advances", tags=("mock", "rtc", "time"))
class RtcCase(CommandCase):
    order = 20

    def run(self, ctx) -> None:
        first = self.command(ctx, "RTC READ")
        second = self.command(ctx, "RTC READ")
        first_value = int(first.rsplit("=", 1)[1])
        second_value = int(second.rsplit("=", 1)[1])
        ctx.check("RTC advances", second_value > first_value, first + second)
