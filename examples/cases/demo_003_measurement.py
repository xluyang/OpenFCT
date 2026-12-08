"""演示用例：接收 MEASURE 事实，由配置判据给出结论。"""

from openfct import BaseCase, register


@register(
    id="DEMO-003",
    title="示例：测量值判据",
    tags=("demo", "criteria"),
)
class MeasurementCase(BaseCase):
    order = 30

    def run(self, ctx) -> None:
        ctx.send("READ")
        # 读完整一行（设备可能分多次返回）；判据引擎在 case 结束后
        # 从 transcript 中解析 MEASURE 行并生成 ctx.check。
        ctx.recv_until(timeout=1.0)
