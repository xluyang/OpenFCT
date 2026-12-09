from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-I2C-001", title="I2C EEPROM write and read", tags=("mock", "i2c", "eeprom"))
class I2cEepromCase(CommandCase):
    order = 90

    def run(self, ctx) -> None:
        self.command(ctx, "I2C WRITE 0x10 5a")
        response = self.command(ctx, "I2C READ 0x10")
        ctx.check("I2C value read back", "value=5a" in response, response)
