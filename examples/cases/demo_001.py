"""通用示例用例：不依赖任何硬件，直接用配置里的值做判定。"""

from hwtestkit import BaseCase, Param, register


@register(
    id="DEMO-001",
    title="示例：配置值校验",
    tags=("demo", "smoke"),
    budget=1.0,
)
class DemoCase(BaseCase):
    order = 10

    params_schema = {
        "value": Param(int, minimum=1, description="用于判定的示例值"),
    }

    def run(self, ctx) -> None:
        value = ctx.params["value"]
        ctx.check("示例值 >= 1", value >= 1, f"value={value}")
