# Release notes

**[English](RELEASE-NOTES-EN.md) · [Deutsch](RELEASE-NOTES-DE.md) · [简体中文](RELEASE-NOTES-ZH-CN.md) · [繁體中文](RELEASE-NOTES-ZH-TW.md)**

## Current development state

- modernized the Go bridge for current Synapse and mautrix-go
- replaced the obsolete agent with WeChatFerry 39.5.2 and WeChat 3.9.12.51
- added Linux integration and single-host Wine deployments
- added Matrix-delivered QR login, remembered-account resume and unattended
  first installation
- fixed agent identity, serialized WCF RPC access and hardened receive startup
- added media parsing and payload-free acknowledgement handling
- added persistent logs, bounded Docker logs and deployment regression tests

## Verified behavior

- text in both directions
- Matrix → WeChat images
- WeChat → Matrix images, PDF files and voice messages
- portal routing and bridge-only restart recovery
- full Go suite, agent tests and single-host deployment tests

See [`deploy/single-host/VALIDATION.md`](../deploy/single-host/VALIDATION.md) for
the distinction between automated, live and still-pending checks.
