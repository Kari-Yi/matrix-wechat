import tempfile
from pathlib import Path
import unittest

from patch_wcferry import patch_client


class ReceivePatchTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.client = Path(self.directory.name) / "client.py"
        self.original = (b'__version__ = "39.5.2.0"\r\n'
                         b'self.msg_socket.dial(self.msg_url, block=True)\r\n' * 2)
        self.client.write_bytes(self.original)

    def test_fresh_install_and_repeated_start(self):
        self.assertTrue(patch_client(self.client))
        patched = self.client.read_bytes()
        self.assertEqual(patched, self.original.replace(b"block=True", b"block=False"))
        self.assertFalse(patch_client(self.client))
        self.assertEqual(self.client.read_bytes(), patched)

    def test_reinstallation_is_repaired(self):
        patch_client(self.client)
        self.client.write_bytes(self.original)
        self.assertTrue(patch_client(self.client))

    def test_partial_patch_is_completed(self):
        self.client.write_bytes(self.original.replace(b"block=True", b"block=False", 1))
        self.assertTrue(patch_client(self.client))

    def test_unexpected_source_is_preserved(self):
        for source in (self.original.replace(b"39.5.2.0", b"40.0.0.0"),
                       self.original.replace(b"self.msg_socket", b"self.other_socket")):
            with self.subTest(source=source):
                self.client.write_bytes(source)
                with self.assertRaises(ValueError):
                    patch_client(self.client)
                self.assertEqual(self.client.read_bytes(), source)
