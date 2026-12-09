from examples.mock_suite.cases._base import CommandCase
from openfct import register


@register("MOCK-AUDIO-001", title="Audio play and record", tags=("mock", "audio", "codec"))
class AudioCase(CommandCase):
    order = 160

    def run(self, ctx) -> None:
        played = self.command(ctx, "AUDIO PLAY")
        recorded = self.command(ctx, "AUDIO RECORD")
        ctx.check("Audio playback completed", "OK PLAY" in played, played)
        ctx.check(
            "Audio recording contains samples",
            "frames=48000" in recorded and "nonzero_ratio=0.62" in recorded,
            recorded,
        )
