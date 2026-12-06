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

## Native Linux agent check (2026-12-05)

- 71 agent tests and 14 deployment tests passed; the Linux run includes both
  Wine/Linux path-mapping cases
- the slim native image built at 2,638,076,552 bytes, about 65 MB above the
  previous Wine-only image while retaining the Windows-Python fallback
- on the isolated 8 GiB test VM, the logged-out agent snapshot used 1.439 GiB
  versus 1.918 GiB for the earlier runtime; this is a point-in-time comparison,
  not a promised capacity figure
- native WCF RPC, Matrix bot ping, QR image upload, Windows-Python fallback and
  reconnect after a bridge-only restart all passed
- a logged-in native-runtime check on 2026-12-06 passed WeChat-to-Matrix photo
  reception, but exposed regressions in Matrix-to-WeChat photo sending,
  WeChat-to-Matrix video reception, and native quoted replies
- fixes for absolute outbound media paths, native video downloads and type-57
  quoted replies pass automated Linux tests; all three still require a fresh
  logged-in live check before they count as restored functionality
- the existing production round-trip evidence above is unchanged; the native
  runtime is not yet demonstrated as feature-equivalent

## Remaining operational checks

- stop, copy and restore the complete Wine volume on an isolated host
- repeat login and message tests after a cold host restart
- monitor peak memory and disk growth over extended operation
- broaden group, mention, revoke and double-puppeting coverage
- live-test full-size and preview fallback handling for incoming stickers

The deployment is intended for controlled use with one Matrix owner and one
dedicated WeChat account. Keep a rollback path and do not treat automated checks
as evidence for behavior that is explicitly listed as pending above.
