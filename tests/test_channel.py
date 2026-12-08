import unittest

from hwtestkit.channel import MockChannel, NullChannel


class TestChannel(unittest.TestCase):
    def test_mock_records_send_and_returns_responses(self):
        channel = MockChannel(["pong", "42"])
        channel.open()
        self.assertTrue(channel.opened)
        channel.send("ping")
        channel.send("count")
        self.assertEqual(channel.sent, ["ping", "count"])
        self.assertEqual(channel.recv(0.01), "pong")
        self.assertEqual(channel.recv(0.01), "42")
        self.assertEqual(channel.recv(0.01), "")
        channel.close()
        self.assertFalse(channel.opened)

    def test_context_manager(self):
        channel = MockChannel()
        with channel:
            self.assertTrue(channel.opened)
        self.assertFalse(channel.opened)

    def test_null_channel(self):
        channel = NullChannel()
        channel.open()
        channel.send("anything")
        self.assertEqual(channel.recv(0.01), "")
        channel.close()


if __name__ == "__main__":
    unittest.main()
