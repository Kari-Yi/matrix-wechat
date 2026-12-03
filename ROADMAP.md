# Roadmap

**[English](ROADMAP.md) · [Deutsch](ROADMAP.de.md) · [简体中文](ROADMAP.zh-CN.md) · [繁體中文](ROADMAP.zh-TW.md)**

## Production hardening

- verify QR login after a cold agent and host restart
- test a complete stopped Wine-volume backup and isolated restore
- add health checks for Matrix, WebSocket, WCF receive and WeChat login
- document and exercise rollback for bridge and agent updates
- measure peak memory and disk growth during extended operation

## Compatibility and features

- broaden group-chat, mention, reply and revoke coverage
- validate double puppeting against current Synapse
- support additional media formats where WeChatFerry exposes stable data
- evaluate newer WeChat/WeChatFerry pairs only in an isolated environment

Changes move into the supported path only after automated regression coverage
and a repeatable end-to-end test.
