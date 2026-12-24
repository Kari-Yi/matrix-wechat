"""Regressions for portal receiver identity and shared WCF RPC access."""

import os
import queue
import sys
import threading
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from wc_backend import WcBackend


class TestIdentity(unittest.TestCase):
    def test_sdk_empty_response_is_not_explicit_logout(self):
        try:
            from wcferry.client import Wcf, wcf_pb2
        except ImportError:
            self.skipTest("requires the pinned WeChatFerry SDK")
        self.backend._wcf = None
        client = types.SimpleNamespace(_send_request=mock.Mock(side_effect=[
            wcf_pb2.Response(), wcf_pb2.Response(status=0), wcf_pb2.Response(status=1),
        ]))
        client.is_login = types.MethodType(Wcf.is_login, client)
        self.backend.hook_recovery = mock.Mock()
        with mock.patch("wcferry.Wcf", return_value=client), \
                mock.patch.dict(os.environ, {"WCF_HOST": "127.0.0.1"}):
            with self.assertRaises(TimeoutError):
                self.backend.is_login()
            self.assertFalse(self.backend.is_login())
            self.assertTrue(self.backend.is_login())
        self.assertEqual(self.backend.hook_recovery.observe.call_args_list,
                         [mock.call(False), mock.call(True), mock.call(True)])

    def setUp(self):
        self.backend = WcBackend(".", lambda event: None)
        self.addCleanup(self.backend.stop)
        self.backend._wcf = mock.Mock()

    def test_login_timeout_is_not_a_logout(self):
        self.backend._wcf.is_login.side_effect = TimeoutError("hook unavailable")
        with self.assertRaises(TimeoutError):
            self.backend.is_login()

    def test_failed_id_rpc_does_not_skip_live_profile(self):
        self.backend._wcf.get_self_wxid.side_effect = TimeoutError()
        self.backend._wcf.get_user_info.return_value = {"wxid": "wxid_live"}
        self.assertTrue(self.backend.ensure_receiving())
        self.assertEqual(self.backend._self, "wxid_live")

    def test_unavailable_profile_never_bypasses_login_check(self):
        self.backend._configured_self = "wxid_expected"
        self.backend._wcf.get_self_wxid.side_effect = TimeoutError()
        self.backend._wcf.get_user_info.side_effect = TimeoutError()
        self.backend._wcf.is_login.side_effect = [False, TimeoutError(), True]
        self.assertFalse(self.backend.ensure_receiving())
        self.assertFalse(self.backend.ensure_receiving())
        self.backend._wcf.enable_receiving_msg.assert_not_called()
        self.assertTrue(self.backend.ensure_receiving())
        self.assertEqual(self.backend._self, "wxid_expected")

    def test_concurrent_login_and_pump_enable_one_listener(self):
        self.backend._self = "wxid_live"
        started = threading.Event()
        release = threading.Event()

        def enable():
            started.set()
            return release.wait(2)

        self.backend._wcf.enable_receiving_msg.side_effect = enable
        workers = [threading.Thread(target=self.backend.ensure_receiving) for _ in range(2)]
        workers[0].start()
        self.assertTrue(started.wait(1))
        workers[1].start()
        release.set()
        for worker in workers:
            worker.join(3)
            self.assertFalse(worker.is_alive())
        self.backend._wcf.enable_receiving_msg.assert_called_once_with()

    def test_refresh_falls_back_to_profile(self):
        self.backend._wcf.get_self_wxid.return_value = ""
        self.backend._wcf.get_user_info.return_value = {"wxid": "wxid_me"}
        self.backend._refresh_self()
        self.assertEqual(self.backend._self, "wxid_me")

    def test_failed_lookups_do_not_report_cached_identity(self):
        self.backend._self = "old"
        self.backend._wcf.get_self_wxid.side_effect = TimeoutError()
        self.backend._wcf.get_user_info.side_effect = TimeoutError()
        self.assertIsNone(self.backend.get_self())

    def test_get_self_caches_profile_identity(self):
        self.backend._wcf.get_self_wxid.return_value = ""
        self.backend._wcf.get_user_info.side_effect = [None, {"wxid": "wxid_me"}]
        self.assertEqual(self.backend.get_self().id, "wxid_me")
        self.assertEqual(self.backend._self, "wxid_me")

    def test_get_login_qr(self):
        self.backend._wcf.get_qrcode.return_value = "https://weixin.qq.com/x/example"
        self.assertEqual(self.backend.get_login_qr(), "https://weixin.qq.com/x/example")

    def test_configured_identity_requires_login(self):
        self.backend._configured_self = "wxid_expected"
        self.backend._wcf.get_self_wxid.return_value = ""
        self.backend._wcf.get_user_info.return_value = {}
        self.backend._wcf.is_login.return_value = False
        self.assertIsNone(self.backend.get_self())
        self.backend._wcf.is_login.return_value = True
        self.assertEqual(self.backend.get_self().id, "wxid_expected")

    def test_live_identity_takes_priority_over_configuration(self):
        self.backend._configured_self = "wxid_expected"
        self.backend._wcf.get_self_wxid.return_value = "wxid_actual"
        self.backend._refresh_self()
        self.assertEqual(self.backend._self, "wxid_actual")

    def test_missing_identity_does_not_emit_or_dedupe_message(self):
        self.backend._wcf.get_self_wxid.return_value = ""
        self.backend._wcf.get_user_info.return_value = {}
        message = types.SimpleNamespace(type=1, sender="wxid_friend", id="42", content="test")
        self.assertIsNone(self.backend._convert(message))
        self.assertNotIn("42", self.backend._history)
        self.backend._wcf.get_user_info.return_value = {"wxid": "wxid_me"}
        event = self.backend._convert(message)
        self.assertEqual(event.chat.id, "wxid_me")
        self.assertEqual(event.content, "test")

    def test_message_reception_is_enabled_after_login(self):
        logged_in = threading.Event()
        self.backend._wcf.get_self_wxid.side_effect = (
            lambda: "wxid_me" if logged_in.is_set() else "")
        self.backend._wcf.get_user_info.return_value = {}
        self.backend._wcf.enable_receiving_msg.return_value = True
        self.backend._wcf.get_msg.side_effect = queue.Empty

        self.backend.start()
        time.sleep(0.1)
        self.backend._wcf.enable_receiving_msg.assert_not_called()
        logged_in.set()
        deadline = time.time() + 2
        while time.time() < deadline and not self.backend._wcf.enable_receiving_msg.called:
            time.sleep(0.05)
        self.backend._wcf.enable_receiving_msg.assert_called_once_with()
        self.assertTrue(self.backend._receiving_enabled)

    def test_rpc_exchanges_are_serialized(self):
        self.backend._wcf = None
        active = 0
        peak = 0
        state_lock = threading.Lock()
        start = threading.Barrier(5)
        results = []

        def exchange(value):
            nonlocal active, peak
            with state_lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.02)
            with state_lock:
                active -= 1
            return value

        client = types.SimpleNamespace(_send_request=exchange)
        module = types.SimpleNamespace(Wcf=mock.Mock(return_value=client))
        with mock.patch.dict(sys.modules, {"wcferry": module}), mock.patch.object(self.backend, "_hook_running", return_value=True):
            connected = self.backend.wcf

        def request(value):
            start.wait()
            results.append(connected._send_request(value))

        threads = [threading.Thread(target=request, args=(value,)) for value in range(4)]
        for thread in threads:
            thread.start()
        start.wait()
        for thread in threads:
            thread.join(timeout=2)
        self.assertEqual(peak, 1)
        self.assertEqual(sorted(results), list(range(4)))

    def test_forced_remote_hook_skips_local_injection_and_probe(self):
        self.backend._wcf = None
        client = types.SimpleNamespace(_send_request=lambda value: value)
        module = types.SimpleNamespace(Wcf=mock.Mock(return_value=client))
        with mock.patch.dict(os.environ, {"WCF_HOST": "127.0.0.1"}), \
                mock.patch.dict(sys.modules, {"wcferry": module}), \
                mock.patch.object(self.backend, "_hook_running") as probe:
            self.assertIs(self.backend.wcf, client)
        probe.assert_not_called()
        module.Wcf.assert_called_once_with(host="127.0.0.1", port=10086, block=False)
