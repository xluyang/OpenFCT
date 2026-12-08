"""通道分帧：一条设备输出可能分多次到达，框架应能重组完整行。"""

import tempfile
import unittest
from pathlib import Path

from openfct import Session, SessionOptions, Status
from openfct.channel import Channel
from openfct.registry import reset_registry


class ChunkChannel(Channel):
    """每次 recv 只吐出一个预设片段，模拟串口分片。"""

    def __init__(self, chunks):
        self._chunks = list(chunks)

    def open(self):
        return None

    def send(self, data):
        return None

    def recv(self, timeout=1.0):
        if not self._chunks:
            return ""
        return self._chunks.pop(0)

    def close(self):
        return None


FRAG_CASE = '''from openfct import BaseCase, register
@register("FRAG-001", title="分片测量")
class C(BaseCase):
    def run(self, ctx):
        ctx.send("go")
        ctx.recv_until(timeout=0.5)
'''


class TestFraming(unittest.TestCase):
    def setUp(self):
        reset_registry()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "frag_case.py").write_text(FRAG_CASE, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()
        reset_registry()

    def _session(self, channel):
        cfg = self.root / "cfg.json"
        cfg.write_text(
            '{"criteria":{"cases":{"FRAG-001":['
            '{"metric":"value","op":">=","value":40,"title":"值达标"}]}}}',
            encoding="utf-8",
        )
        opts = SessionOptions(
            case_dirs=[self.root],
            case_tokens=["FRAG-001"],
            config_path=cfg,
            use_db=False,
        )
        return Session(opts, channel=channel)

    def test_recv_until_reassembles_split_measure(self):
        chunks = [
            'MEASURE {"schema":1,"case":"FRAG-001","metrics":{"',
            'value":42',
            '}}\n',
        ]
        session = self._session(ChunkChannel(chunks))
        plan = session.prepare()
        self.assertTrue(plan.ok)
        result = session.run()
        self.assertEqual(result.status, Status.PASS)
        self.assertEqual(result.cases[0].checks[0].name, "值达标")

    def test_recv_until_keeps_trailing_data_for_next_read(self):
        chunks = ["PONG\nMORE ", "DATA\n"]
        channel = ChunkChannel(chunks)
        first = channel.recv_until(timeout=0.5)
        second = channel.recv_until(timeout=0.5)
        self.assertEqual(first, "PONG\n")
        self.assertEqual(second, "MORE DATA\n")

    def test_recv_until_returns_partial_on_timeout(self):
        channel = ChunkChannel(["half ", "line"])
        self.assertEqual(channel.recv_until(timeout=0.05), "half line")


if __name__ == "__main__":
    unittest.main()
