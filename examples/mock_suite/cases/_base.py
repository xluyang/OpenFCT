"""Shared helpers for the hardware-free mock suite."""

from openfct import BaseCase


class CommandCase(BaseCase):
    """Reset the simulated bench before each case and send one-line commands."""

    def setup(self, ctx) -> None:
        self.command(ctx, "SYS RESET")

    @staticmethod
    def command(ctx, line: str) -> str:
        ctx.send(line + "\n")
        return ctx.recv_until(timeout=0.05)
