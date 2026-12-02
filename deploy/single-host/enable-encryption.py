#!/usr/bin/env python3
"""Safely enable end-to-bridge encryption in an existing deployment."""

import argparse
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional

import yaml


def enable_encryption(config_path: Path) -> Optional[Path]:
    config_path = config_path.resolve()
    original_stat = config_path.stat()
    original = config_path.read_bytes()
    data = yaml.safe_load(original.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("bridge config must contain a YAML object")

    bridge = data.setdefault("bridge", {})
    if not isinstance(bridge, dict):
        raise ValueError("bridge config section must be a YAML object")
    encryption = bridge.setdefault("encryption", {})
    if not isinstance(encryption, dict):
        raise ValueError("bridge.encryption must be a YAML object")

    changed = False
    if bridge.get("migrate_existing_to_encryption") is not True:
        bridge["migrate_existing_to_encryption"] = True
        changed = True
    for key, value in (("allow", True), ("default", True),
                       ("appservice", False), ("require", False)):
        if encryption.get(key) != value:
            encryption[key] = value
            changed = True
    if not changed:
        return None

    backup_path = config_path.with_name(config_path.name + ".before-e2ee")
    if not backup_path.exists():
        shutil.copy2(config_path, backup_path)
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            os.chown(backup_path, original_stat.st_uid, original_stat.st_gid)

    rendered = yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8")
    mode = config_path.stat().st_mode & 0o777
    temp_name = ""
    try:
        with tempfile.NamedTemporaryFile(
                mode="wb", dir=config_path.parent, prefix=config_path.name + ".",
                suffix=".tmp", delete=False) as temp:
            temp_name = temp.name
            temp.write(rendered)
            temp.flush()
            os.fsync(temp.fileno())
        os.chmod(temp_name, mode)
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            os.chown(temp_name, original_stat.st_uid, original_stat.st_gid)
        os.replace(temp_name, config_path)
    except Exception:
        if temp_name:
            Path(temp_name).unlink(missing_ok=True)
        shutil.copy2(backup_path, config_path)
        raise
    return backup_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Enable Matrix end-to-bridge encryption for newly created rooms")
    parser.add_argument(
        "config", nargs="?", type=Path,
        default=Path(__file__).resolve().parent / "data/bridge/config.yaml")
    args = parser.parse_args()
    backup = enable_encryption(args.config)
    if backup is None:
        print("Encryption is already enabled; configuration unchanged.")
    else:
        print(f"Encryption enabled. Rollback configuration: {backup}")
    print("Existing Matrix rooms will be migrated when the bridge starts.")


if __name__ == "__main__":
    main()
