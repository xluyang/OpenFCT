"""串口 Channel 的离线测试：假 pyserial 对象，不打开真实串口。"""

import tempfile
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from openfct import Session, SessionOptions, Status
from openfct.registry import reset_registry
from openfct.serial_channel import SerialChannel


class FakeSerial:
    created: list["FakeSerial"] = []
    feed: deque = deque()

    def __init__(self, port, baud, timeout):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.sent = bytearray()
        self.closed = False
        FakeSerial.created.append(self)

    @property
    def in_waiting(self):
        return len(FakeSerial.feed[0]) if FakeSerial.feed else 0

    def read(self, size):
        if not FakeSerial.feed:
            return b""
        return FakeSerial.feed.popleft()

    def write(self, data):
        self.sent.extend(data)

    def flush(self):
        return None

    def reset_input_buffer(self):
        return None

    def close(self):
        self.closed = True


def fake_serial_module():
    return SimpleNamespace(Serial=FakeSerial)


class SerialChannelTest(unittest.TestCase):
    def setUp(self):
        FakeSerial.created = []
        FakeSerial.feed = deque()
        self.channels: list[SerialChannel] = []

    def tearDown(self):
        for channel in self.channels:
            channel.close()

    def make(self) -> SerialChannel:
        channel = SerialChannel("COM9", baud=9600)
        self.channels.append(channel)
        return channel

    def current_fake(self) -> FakeSerial:
        self.assertTrue(FakeSerial.created)
        return FakeSerial.created[-1]

    def test_open_requires_pyserial(self):
        with patch.dict("sys.modules", {"serial": None}):
            with self.assertRaises(RuntimeError) as ctx:
                self.make().open()
        self.assertIn("pyserial", str(ctx.exception))

    def test_send_and_recv_roundtrip(self):
        channel = self.make()
        with patch.dict("sys.modules", {"serial": fake_serial_module()}):
            channel.open()
            FakeSerial.feed.append(b"pong\n")
            channel.send("ping")
            self.assertEqual(channel.recv_until(timeout=0.5), "pong\n")
            self.assertEqual(bytes(self.current_fake().sent), b"ping")

    def test_recv_until_reassembles_split_measure(self):
        channel = self.make()
        with patch.dict("sys.modules", {"serial": fake_serial_module()}):
            channel.open()
            FakeSerial.feed.extend(
                [
                    b'MEASURE {"schema":1,"case":"SER-001","metrics":{"',
                    b"value\":42",
                    b"}}\nREST\n",
                ]
            )
            line = channel.recv_until(timeout=0.5)
            self.assertIn('"value":42', line)
            self.assertEqual(channel.recv_until(timeout=0.5), "REST\n")

    def test_close_idempotent_and_blocks_send_after_close(self):
        channel = self.make()
        with patch.dict("sys.modules", {"serial": fake_serial_module()}):
            channel.open()
        channel.close()
        channel.close()
        self.assertTrue(self.current_fake().closed)
        with self.assertRaises(RuntimeError):
            channel.send("x")


class SessionThroughSerialTest(unittest.TestCase):
    def setUp(self):
        FakeSerial.created = []
        FakeSerial.feed = deque()

    def test_criteria_over_serial_channel(self):
        reset_registry()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ser_case.py").write_text(
                "from openfct import BaseCase, register\n"
                "@register('SER-001')\n"
                "class C(BaseCase):\n"
                "    def run(self, ctx):\n"
                "        ctx.send('read\\n')\n"
                "        ctx.recv_until(timeout=0.2)\n",
                encoding="utf-8",
            )
            cfg = root / "cfg.json"
            cfg.write_text(
                '{"criteria":{"cases":{"SER-001":['
                '{"metric":"value","op":">=","value":40,"title":"值达标"}]}}}',
                encoding="utf-8",
            )
            opts = SessionOptions(
                case_dirs=[root],
                case_tokens=["SER-001"],
                config_path=cfg,
                use_db=False,
            )
            channel = SerialChannel("COM9")
            session = Session(opts, channel=channel)
            with patch.dict("sys.modules", {"serial": fake_serial_module()}):
                plan = session.prepare()
                self.assertTrue(plan.ok)
                FakeSerial.feed.append(
                    b'MEASURE {"schema":1,"case":"SER-001","metrics":{"value":42}}\n'
                )
                result = session.run()
            self.assertEqual(result.status, Status.PASS)
            self.assertEqual(result.cases[0].checks[0].name, "值达标")


if __name__ == "__main__":
    unittest.main()
