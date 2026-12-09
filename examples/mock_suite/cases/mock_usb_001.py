from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-USB-001", title="USB host port enumeration", tags=("mock", "usb", "host"))
class UsbCase(CommandCase):
    order = 180

    def run(self, ctx) -> None:
        response = self.command(ctx, "USB SCAN")
        ctx.check("Four USB ports enumerated", response.count("port=") == 4, response)
