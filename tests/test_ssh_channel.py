"""SSH Channel 的离线测试：用假 paramiko 对象，不连真实设备。"""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from openfct import Session, SessionOptions, Status
from openfct.registry import reset_registry
from openfct.ssh_channel import SshChannel


class FakeChannel:
    executed: list[str] = []

    def __init__(self, response: bytes):
        self.response = response

    def set_combine_stderr(self, flag):
        return None

    def settimeout(self, value):
        return None

    def exec_command(self, cmd):
        FakeChannel.executed.append(cmd)

    def recv_ready(self):
        return bool(self.response)

    def recv(self, size):
        data = self.response
        self.response = b""
        return data

    def exit_status_ready(self):
        return not self.response

    def recv_exit_status(self):
        return 0

    def close(self):
        return None


class FakeTransport:
    def __init__(self):
        self.active = True

    def is_active(self):
        return self.active

    def open_session(self):
        return FakeChannel(b"")


class FakeClient:
    def __init__(self):
        self.closed = False
        self.transport = FakeTransport()
        self.connect_kwargs = {}
        self.system_host_keys_loaded = False
        self.host_keys_files: list[str] = []

    def load_system_host_keys(self):
        self.system_host_keys_loaded = True

    def load_host_keys(self, path):
        self.host_keys_files.append(path)

    def set_missing_host_key_policy(self, policy):
        self.policy = policy

    def connect(self, **kwargs):
        self.connect_kwargs = kwargs

    def get_transport(self):
        return self.transport

    def close(self):
        self.closed = True


def fake_paramiko(response: bytes) -> SimpleNamespace:
    class AutoAddPolicy:
        pass

    class RejectPolicy:
        pass

    class Client(FakeClient):
        def get_transport(self):
            transport = super().get_transport()

            def open_session():
                return FakeChannel(response)

            transport.open_session = open_session
            return transport

    return SimpleNamespace(
        SSHClient=Client,
        AutoAddPolicy=AutoAddPolicy,
        RejectPolicy=RejectPolicy,
    )


class SshChannelTest(unittest.TestCase):
    def setUp(self):
        FakeChannel.executed = []

    def make(self, response: bytes = b"") -> SshChannel:
        return SshChannel("192.0.2.10", user="root", password="example-only")

    def test_open_requires_paramiko(self):
        with patch.dict("sys.modules", {"paramiko": None}):
            with self.assertRaises(RuntimeError) as ctx:
                self.make().open()
        self.assertIn("paramiko", str(ctx.exception))

    def test_unknown_host_key_is_rejected_by_default(self):
        channel = self.make()
        fake = fake_paramiko(b"")
        with patch.dict("sys.modules", {"paramiko": fake}):
            channel.open()
        self.assertIsInstance(channel._client.policy, fake.RejectPolicy)

    def test_unknown_host_key_requires_explicit_opt_in(self):
        channel = SshChannel(
            "192.0.2.10",
            user="root",
            password="example-only",
            allow_unknown_host_key=True,
        )
        fake = fake_paramiko(b"")
        with patch.dict("sys.modules", {"paramiko": fake}):
            channel.open()
        self.assertIsInstance(channel._client.policy, fake.AutoAddPolicy)

    def test_send_executes_lines_and_recv_returns_output(self):
        channel = self.make()
        with patch.dict("sys.modules", {"paramiko": fake_paramiko(b"Linux board\n")}):
            channel.open()
            channel.send("uname -a\n")
            self.assertEqual(channel.recv(0.1), "Linux board\n")
        self.assertEqual(FakeChannel.executed, ["uname -a"])

    def test_partial_lines_are_buffered_until_newline(self):
        channel = self.make()
        with patch.dict("sys.modules", {"paramiko": fake_paramiko(b"pong\n")}):
            channel.open()
            channel.send("ping")
            channel.send("\n")
            self.assertEqual(FakeChannel.executed, ["ping"])
            self.assertEqual(channel.recv(0.1), "pong\n")

    def test_recv_until_reassembles_lines_and_keeps_remainder(self):
        channel = self.make()
        with patch.dict(
            "sys.modules", {"paramiko": fake_paramiko(b"line1\nline2\n")}
        ):
            channel.open()
            channel.send("two_lines\n")
            self.assertEqual(channel.recv_until(timeout=0.1), "line1\n")
            self.assertEqual(channel.recv_until(timeout=0.1), "line2\n")

    def test_close_is_idempotent_and_send_after_close_fails(self):
        channel = self.make()
        with patch.dict("sys.modules", {"paramiko": fake_paramiko(b"")}):
            channel.open()
        channel.close()
        channel.close()
        with self.assertRaises(RuntimeError):
            channel.send("uname -a\n")


class SessionThroughSshTest(unittest.TestCase):
    def test_criteria_over_ssh_channel(self):
        reset_registry()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ssh_case.py").write_text(
                "from openfct import BaseCase, register\n"
                "@register('SSH-001')\n"
                "class C(BaseCase):\n"
                "    def run(self, ctx):\n"
                "        ctx.send('run_measure\\n')\n"
                "        ctx.recv_until(timeout=0.1)\n",
                encoding="utf-8",
            )
            cfg = root / "cfg.json"
            cfg.write_text(
                '{"criteria":{"cases":{"SSH-001":['
                '{"metric":"value","op":">=","value":40,"title":"值达标"}]}}}',
                encoding="utf-8",
            )
            opts = SessionOptions(
                case_dirs=[root],
                case_tokens=["SSH-001"],
                config_path=cfg,
                use_db=False,
            )
            channel = SshChannel(
                "192.0.2.10",
                user="root",
                password="example-only",
            )
            session = Session(opts, channel=channel)
            with patch.dict(
                "sys.modules",
                {"paramiko": fake_paramiko(
                    b'MEASURE {"schema":1,"case":"SSH-001","metrics":{"value":42}}\n'
                )},
            ):
                plan = session.prepare()
                self.assertTrue(plan.ok)
                result = session.run()
            self.assertEqual(result.status, Status.PASS)
            self.assertEqual(result.cases[0].checks[0].name, "值达标")


if __name__ == "__main__":
    unittest.main()
