import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hook_recovery import HookRecovery


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.path = work.name
        self.guard = HookRecovery(self.path)
        exit_patch = mock.patch("hook_recovery.os._exit")
        self.exit = exit_patch.start()
        self.addCleanup(exit_patch.stop)

    def observe(self, seconds, answered=False):
        with mock.patch("hook_recovery.time.monotonic", return_value=seconds):
            self.guard.observe(answered)

    def test_requires_both_count_and_elapsed_time(self):
        for seconds in (0, 10, 20, 59):
            self.observe(seconds)
        self.exit.assert_not_called()
        self.observe(60)
        self.exit.assert_called_once_with(75)
        self.assertTrue(self.guard.marker.exists())

    def test_success_or_long_gap_breaks_failure_streak(self):
        self.observe(0)
        self.observe(60)
        self.observe(90, True)
        for seconds in (120, 180, 400, 460):
            self.observe(seconds)
        self.exit.assert_not_called()

    def test_restart_guard_survives_process_and_requires_stable_recovery(self):
        for seconds in (0, 30, 60):
            self.observe(seconds)
        self.guard = HookRecovery(self.path)
        for seconds in (80, 110, 140):
            self.observe(seconds)
        self.exit.assert_called_once_with(75)
        for seconds in (150, 210, 270):
            self.observe(seconds, True)
        self.assertTrue(self.guard.marker.exists())
        os.utime(self.guard.marker, (1, 1))
        for seconds in (300, 330, 360):
            self.observe(seconds)
        self.exit.assert_called_once_with(75)
        for seconds in (390, 450, 510):
            self.observe(seconds, True)
        self.assertFalse(self.guard.marker.exists())
        for seconds in (540, 570, 600):
            self.observe(seconds)
        self.assertEqual(self.exit.call_count, 2)

    def test_missing_storage_prevents_restart(self):
        self.guard = HookRecovery(Path(self.path) / "missing")
        with self.assertLogs("agent.recovery", level="WARNING"):
            for seconds in (0, 30, 60):
                self.observe(seconds)
        self.exit.assert_not_called()
