from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-IMU-002", title="Gyroscope bias", tags=("mock", "imu", "gyro"))
class GyroCase(CommandCase):
    order = 130

    def run(self, ctx) -> None:
        self.command(ctx, "IMU GYRO")
