# WeChatFerry agent

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

This Python agent connects the Go bridge to WeChatFerry 39.5.2 and WeChat
3.9.12.51. It replaces the obsolete ComWeChatRobot agent used by the original
project.

The supported deployment is [`../deploy/single-host`](../deploy/single-host).
It runs this Python agent natively on Linux by default while WeChat and the
WeChatFerry hook remain under Wine. The persistent volume contains the WeChat
installation and profile, not the native Python environment. A Windows-Python
compatibility fallback is available with `AGENT_RUNTIME=windows`.
When a Matrix user runs `!wechat login`, the agent resumes a remembered account
and reports required phone confirmation. For a fresh session it requests the
login payload from WeChatFerry, renders it as a PNG and returns it to Matrix.

## Direct Windows development

1. Install the pinned WeChat version and 64-bit Python 3.12.
2. Install `requirements.txt`.
3. Copy `config.example.yaml` to an ignored local configuration.
4. Start `python agent.py -c config.yaml`.
5. Run `!wechat login` in the Matrix bot room.

The Linux image uses `requirements-native.txt`, which intentionally excludes
WeChatFerry's code-generation-only gRPC tools. Direct Windows development and
the compatibility fallback continue to use `requirements.txt`.

## Tests

```sh
python -m unittest discover -s tests -v
```

## Limitations

- One agent instance is intended for one Matrix user and one WeChat account.
- Messages typed directly in the WeChat GUI are filtered with other self-echoes.
- Incoming store stickers may fall back to their static preview when WeChat's
  full-size CDN asset is unavailable.
- Replies sent to WeChat fall back to text; outbound video falls back to a file.
- Group administration and presence are not implemented.
- WeChatFerry is version-specific and hook-based; upgrading either component
  independently can break the agent or put the account at risk.
