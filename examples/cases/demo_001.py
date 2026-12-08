"""通用示例用例：不依赖任何硬件，直接用配置里的值做判定。"""

from hwtestkit import BaseCase, register


@register(
    id="DEMO-001",
    title="示例：配置值校验",
    tags=("demo", "smoke"),
    budget=1.0,
)
class DemoCase(BaseCase):
    order = 10

    def run(self, ctx) -> None:
        value = int(ctx.cfg.get("demo", {}).get("value", 42))
        ctx.check("示例值 >= 1", value >= 1, f"value={value}")
