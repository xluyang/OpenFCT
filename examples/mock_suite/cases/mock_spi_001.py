from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-SPI-001", title="SPI NOR identification", tags=("mock", "spi", "flash"))
class SpiFlashCase(CommandCase):
    order = 30

    def run(self, ctx) -> None:
        response = self.command(ctx, "SPI FLASH ID")
        ctx.check("JEDEC ID returned", "jedec=000001" in response, response)
