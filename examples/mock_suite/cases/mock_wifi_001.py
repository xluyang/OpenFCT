from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-WIFI-001", title="Wi-Fi scan metrics", tags=("mock", "wifi", "wireless"))
class WifiCase(CommandCase):
    order = 100

    def run(self, ctx) -> None:
        self.command(ctx, "WIFI SCAN")
