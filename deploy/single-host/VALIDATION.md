# Validation — 2026-11-22

- Python agent regression suite: 45 tests passed, including account identity and concurrent RPC regressions.
- Single-host configuration tests: 3 tests passed (secret preservation,
  conflict rejection, service/port scope).
- Bash syntax checks: setup, asset download, entrypoint and diagnostic script passed.
- Docker Compose configuration validated on Debian x86_64.
- Wine agent image built successfully on the Linux test VM.
- Container started successfully as UID 10001; Wine profile persisted in a named volume.
- Windows Python 3.12.10 and all agent requirements installed successfully under Wine.
- noVNC reachable through an SSH tunnel; WeChat 3.9.12.51 installer rendered.
- Text and a PNG image sent through Matrix reached the WeChat test contact.
- An incoming WeChat text reached the original Matrix portal with the correct account receiver after the identity repair.
- Logged-in agent memory usage was approximately 2.68 GiB on the 4 GiB test VM.

Remaining checks include incoming media on Linux and unattended restart persistence.

The test agent connects to the existing Matrix bridge on port 20002. Both WCF channels connect. The deployment uses an existing homeserver.

This deployment remains experimental.

## Remaining limitations

- Media acknowledgements without a repeated payload are now accepted. Regression tests cover seven event types, valid image data and rejection of malformed image data; the full Go suite passed. The rebuilt bridge was deployed on November 22: a fresh PNG acknowledgement was processed successfully without the previous JSON parsing error, and the recipient confirmed delivery. The existing agent reconnected automatically after the bridge replacement without an agent restart.
- WCF can report an active login while returning an empty account ID and profile under Wine. The optional `self_wxid` setting supplies the configured account ID in this case. Update it when changing accounts.
- The startup script applies the nonblocking receive-socket patch on every start, including after dependency reinstallation. Seven deployment tests pass locally and on the VM. Tests against a copy of the installed WCF source confirm that the original and already-patched cases produce the expected file. The rebuilt image was deployed and its startup log confirmed the patch check. A fresh incoming text was verified in the original Matrix portal with the correct sender and receiver after deployment. Both WCF channels remained connected with zero container restarts.
- Restarting WeChat may require a fresh phone login confirmation.
- The startup script handles stale X11 files after a failed start and limits forced Wine initialization to initial setup.
