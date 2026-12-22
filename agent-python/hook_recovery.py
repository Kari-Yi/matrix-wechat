"""Bounded recovery for the native single-host agent, driven by existing RPCs."""
import logging
import os
from pathlib import Path
import time

log = logging.getLogger("agent.recovery")


class HookRecovery:
    """Called under the backend's RPC lock, including for backfill probes."""

    def __init__(self, workdir):
        self.marker = Path(workdir) / ".hook-restart"
        self.first = None
        self.last = None
        self.count = 0
        self.healthy = None
        self.warned = False

    def observe(self, answered):
        now = time.monotonic()
        # Do not combine isolated failures (or successes) hours apart.
        if self.last is not None and now - self.last > 180:
            self.first = self.healthy = None
            self.count = 0
        self.last = now
        if answered:
            self.count = 0
            self.first = None
            if self.healthy is None:
                self.healthy = now
            if now - self.healthy >= 120:
                try:
                    if time.time() - self.marker.stat().st_mtime >= 1800:
                        self.marker.unlink()
                        self.warned = False
                        log.info("Hook recovery rearmed after stable responses")
                except FileNotFoundError:
                    pass
                except OSError:
                    log.exception("Could not clear hook restart guard")
            return

        self.healthy = None
        if self.first is None:
            self.first = now
        self.count += 1
        if self.count < 3 or now - self.first < 60:
            return
        try:
            # Exclusive create survives container restarts. Fail closed if
            # the persistent work directory is unwritable or already guarded.
            self.marker.touch(mode=0o600, exist_ok=False)
        except OSError as exc:
            if not self.warned:
                log.warning("Hook restart suppressed; check agent logs and recovery guard: %s", exc)
                self.warned = True
            return
        log.error("WeChatFerry login probes failed %d times over %.0fs; restarting agent",
                  self.count, now - self.first)
        # The entrypoint waits for this process and stops Wine on exit.
        # Avoid SDK shutdown RPCs and worker joins against an unresponsive hook.
        os._exit(75)
