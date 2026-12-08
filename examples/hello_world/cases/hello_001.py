"""模板用例：参数 + 判据驱动。"""

from openfct import BaseCase, Param, register


@register(
    id="HELLO-001",
    title="模板：下限校验",
    tags=("template", "smoke"),
    budget=1.0,
)
class HelloCase(BaseCase):
    order = 10
    params_schema = {
        "minimum": Param(float, minimum=0, description="采样下限"),
    }

    def run(self, ctx) -> None:
        value = ctx.params["minimum"] + 1
        ctx.check("采样值不低于下限", value >= ctx.params["minimum"], f"value={value}")
