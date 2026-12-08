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
        # 判据引擎在 case 结束后从 transcript 中解析此行并生成 ctx.check。
        ctx.recv(timeout=1.0)
