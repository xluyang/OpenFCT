from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-SPI-002", title="SPI loopback", tags=("mock", "spi", "loopback"))
class SpiLoopbackCase(CommandCase):
    order = 40

    def run(self, ctx) -> None:
        payload = "a55a1234"
        response = self.command(ctx, f"SPI LOOP {payload}")
        ctx.check("SPI payload echoed", f"OK LOOP={payload}" in response, response)
