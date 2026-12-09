from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-IMU-001", title="Accelerometer stability", tags=("mock", "imu", "accel"))
class AccelCase(CommandCase):
    order = 120

    def run(self, ctx) -> None:
        self.command(ctx, "IMU ACCEL")
