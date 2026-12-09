from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-ETH-001", title="Ethernet link and ping", tags=("mock", "ethernet", "network"))
class EthernetCase(CommandCase):
    order = 170

    def run(self, ctx) -> None:
        link = self.command(ctx, "ETH LINK")
        ping = self.command(ctx, "ETH PING")
        ctx.check("Ethernet link is up", "up=1" in link, link)
        ctx.check("Ethernet ping has no loss", "loss=0" in ping, ping)
