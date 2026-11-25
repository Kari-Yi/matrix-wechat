"""wcferry smoke test / diagnostic tool (run on the Windows VM).

Validates SDK injection + login state and dumps raw message field layouts,
so the backend parser (wc_backend.py) can be checked against the real API
before/while wiring up the bridge.

Usage (inside the repo, with the venv):
  .venv\\Scripts\\python tools\\wcf_smoke.py --print-types --dump 10

WeChat must be running (and ideally logged in) first.
"""

import argparse
import json
import time

from wcferry import Wcf


def main() -> None:
    ap = argparse.ArgumentParser(description="wcferry smoke test")
    ap.add_argument("--print-types", action="store_true",
                    help="print the full message type table (get_msg_types)")
    ap.add_argument("--dump", type=int, default=0,
                    help="dump N raw incoming messages as JSON (needs receiving enabled)")
    ap.add_argument("--timeout", type=int, default=120,
                    help="seconds to wait for --dump messages")
    args = ap.parse_args()

    wcf = Wcf(block=False)
    print("wcf initialized")
    print("is_login:", wcf.is_login())
    print("self_wxid:", wcf.get_self_wxid())
    try:
        print("user_info:", json.dumps(wcf.get_user_info(), ensure_ascii=False, default=str))
    except Exception as e:
        print("user_info: ERROR", e)
    try:
        n_contacts = len(wcf.get_contacts())
        groups = [c.get("wxid") for c in wcf.get_contacts()
                  if str(c.get("wxid", "")).endswith("@chatroom")]
        print(f"contacts: {n_contacts}, groups: {len(groups)}")
    except Exception as e:
        print("contacts: ERROR", e)

    if args.print_types:
        try:
            types = wcf.get_msg_types()
            print("msg_types:", json.dumps(types, ensure_ascii=False, default=str))
        except Exception as e:
            print("msg_types: ERROR", e)

    if args.dump:
        if not wcf.enable_receiving_msg():
            print("enable_receiving_msg failed")
            return
        print(f"waiting for {args.dump} messages (max {args.timeout}s) ...")
        deadline = time.time() + args.timeout
        n = 0
        while n < args.dump and time.time() < deadline:
            try:
                msg = wcf.get_msg(block=False)
            except Exception:
                time.sleep(0.2)
                continue
            rec = {
                "id": getattr(msg, "id", None),
                "type": getattr(msg, "type", None),
                "ts": getattr(msg, "ts", None),
                "sign": getattr(msg, "sign", None),
                "sender": getattr(msg, "sender", None),
                "roomid": getattr(msg, "roomid", None),
                "content": getattr(msg, "content", None),
                "xml": getattr(msg, "xml", None),
                "thumb": getattr(msg, "thumb", None),
                "extra": getattr(msg, "extra", None),
                "from_self": msg.from_self() if callable(getattr(msg, "from_self", None)) else None,
            }
            print("RAWMSG", json.dumps(rec, ensure_ascii=False))
            n += 1
        print(f"dumped {n} messages")


if __name__ == "__main__":
    main()
