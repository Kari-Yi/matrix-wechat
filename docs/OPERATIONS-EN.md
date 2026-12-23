# Operations

New WeChat voice notes carry the Matrix voice marker plus duration and waveform when analysis succeeds. Display depends on the client. Previously delivered audio files remain unchanged.

**[English](OPERATIONS-EN.md) · [Deutsch](OPERATIONS-DE.md) · [简体中文](OPERATIONS-ZH-CN.md) · [繁體中文](OPERATIONS-ZH-TW.md)**

## Business profile pictures

For official accounts (`gh_`) and WeCom contacts (`@openim`), database lookups
prefer a local WeChat thumbnail and fall back to the available image URL.
Send `sync contacts --contact-avatars` in the bot room after updating. This
refreshes all contacts. Allow up to five minutes for cached results to expire
before retrying. An image requires local data or a reachable URL.

## Health

The native single-host container enables recovery by default. After at least
three consecutive unanswered WeChatFerry login probes spanning at least 60
seconds, the agent exits with code 75. Docker's `restart: unless-stopped`
restarts the agent, Wine and WeChat. The bridge stays up. Any valid reply,
including signed out, or a gap over three minutes resets the streak.
Without probes there is no automatic restart.

The persistent agent work directory holds a `.hook-restart` guard. It clears
only after 30 minutes and at least two minutes of valid replies. Failure to
create the guard prevents the restart. Check agent logs for `Hook restart suppressed`.
WeChat may require phone confirmation after startup. Set `hook_recovery: false`
in `agent-config.yaml` and restart the agent to disable recovery.

If `ping` reports an unknown login status, the status check failed. Save both
services' logs before restarting the agent. Retry `ping` after reconnection
and use `login` if WeChat confirms that you are signed out.

1. Check that both containers are running without restart loops.
2. Review recent logs for WebSocket, WCF or login errors.
3. Run `!wechat ping` in the bot room.
4. After a restart, send one test message in each direction.

Running processes alone do not prove that the WeChat session or receive channel
is healthy.

```sh
docker compose ps
docker compose logs --tail=100 matrix-wechat agent
docker inspect -f 'status={{.State.Status}} restarts={{.RestartCount}}' CONTAINER
```

## Login recovery

If WeChat is logged out, run `!wechat login`. The agent resumes a remembered
account and tells the user when phone confirmation is required. A fresh session
receives a QR image in Matrix. If the automatic flow fails or the client needs
manual recovery, start the loopback-only console with
`docker compose --profile recovery up -d recovery` and stop it afterwards.

## Agent runtime rollback

Native Linux Python is the default (`AGENT_RUNTIME=native`). If a regression
only affects that runtime, set `AGENT_RUNTIME=windows` in `.env` and recreate
only the agent. Do not remove the Wine volume. Confirm WCF startup, `!wechat
ping`, QR/phone confirmation and one message in each direction after switching.

## Updates and rollback

1. Back up the current state and record the running image IDs.
2. Run automated and isolated integration tests.
3. Build candidate images without deleting the current volumes.
4. Replace one service at a time.
5. Verify login, text, media and persistence; roll back on failure.

Do not upgrade WeChat and WeChatFerry independently.

## Backup

Stop both containers and back up `data/bridge`, `data/agent`,
`agent-config.yaml` and the named Wine volume. The backup contains tokens,
messages and account data. Encrypt it, restrict access and test restoration on
an isolated host.

## Security

- restrict the appservice port to the homeserver network;
- keep WCF, agent WebSocket, VNC and noVNC off public networks;
- protect appservice tokens, agent secrets and Wine data;
- use a dedicated WeChat account and avoid bulk messaging.

## Matrix encryption

For new portal and management rooms, `bridge.encryption.allow` and
`bridge.encryption.default` must be enabled together. Configuration is rejected
when `default` or `require` is set without `allow`.

Encryption protects the Matrix leg up to the bridge. The bridge decrypts
messages because they must be translated for WeChat, so back up the bridge
database together with its crypto keys.

With `bridge.migrate_existing_to_encryption: true`, known management, direct and
group rooms are migrated at startup. The bridge bot joins private portals first.
A room is marked encrypted in the database only after the encryption state was
successfully applied. Migration is repeatable and logs failures per room. An
encryption state event cannot be removed once set.

For an existing single-host installation,
`deploy/single-host/enable-encryption.py` enables support and the default for
new and existing rooms. It creates a one-time `config.yaml.before-e2ee` rollback
copy and writes atomically.
