# Validation

**[English](VALIDATION.md) · [Deutsch](VALIDATION.de.md) · [简体中文](VALIDATION.zh-CN.md) · [繁體中文](VALIDATION.zh-TW.md)**

## Automated checks

- the full Go suite passes with `-tags goolm`
- agent protocol, identity, media and QR-login regressions pass
- single-host configuration, silent-install and WCF patch tests pass
- both Compose deployments parse successfully
- deployment shell scripts pass syntax checks

## Live checks completed

- WeChat 3.9.12.51 and WeChatFerry 39.5.2 run under Wine
- Matrix → WeChat text and PNG delivery
- WeChat → Matrix text, JPEG, PDF and voice delivery
- downloaded Matrix media had the expected MIME types and file signatures
- the unattended first installation reached the Matrix QR-login flow
- QR login and remembered-account phone confirmation completed successfully
- new and existing bridge rooms were enabled for end-to-bridge encryption
- contact and group names and avatars synchronized to existing portals
- a bridge-only restart reconnected automatically and passed a fresh round trip
- bridge database online backup and isolated SQLite restore passed integrity checks

## Remaining operational checks

- stop, copy and restore the complete Wine volume on an isolated host
- repeat login and message tests after a cold host restart
- monitor peak memory and disk growth over extended operation
- broaden group, mention, revoke and double-puppeting coverage
- live-test full-size and preview fallback handling for incoming stickers

The deployment is intended for controlled use with one Matrix owner and one
dedicated WeChat account. Keep a rollback path and do not treat automated checks
as evidence for behavior that is explicitly listed as pending above.
