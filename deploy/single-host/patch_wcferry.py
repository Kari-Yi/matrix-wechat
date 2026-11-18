"""Apply the receive connection fix to the pinned Wine installation."""

import os
from pathlib import Path
import sys
import tempfile


def patch_client(path):
    path = Path(path)
    source = path.read_bytes()
    old = b"self.msg_socket.dial(self.msg_url, block=True)"
    new = b"self.msg_socket.dial(self.msg_url, block=False)"
    if b'__version__ = "39.5.2.0"' not in source:
        raise ValueError("Unsupported wcferry version for receive fix")
    if source.count(old) + source.count(new) != 2:
        raise ValueError("Unexpected wcferry receive implementation")
    if old not in source:
        return False
    updated = source.replace(old, new)
    compile(updated, str(path), "exec")
    # Replace atomically so interrupted starts can safely retry the patch.
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".receive-fix-")
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(updated)
        os.chmod(temporary, path.stat().st_mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return True


if __name__ == "__main__":
    changed = patch_client(sys.argv[1])
    print("WCF receive fix applied" if changed else "WCF receive fix already present")
