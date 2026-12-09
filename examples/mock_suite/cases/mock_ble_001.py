from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-BLE-001", title="Bluetooth scan metrics", tags=("mock", "bluetooth", "wireless"))
class BleCase(CommandCase):
    order = 110

    def run(self, ctx) -> None:
        self.command(ctx, "BLE SCAN")
