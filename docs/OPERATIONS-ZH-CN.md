# 运维

新收到的微信语音消息会添加 Matrix 语音标记，分析成功时还会附带时长和波形。显示方式取决于客户端。已发送到 Matrix 的音频文件保持不变。

**[English](OPERATIONS-EN.md) · [Deutsch](OPERATIONS-DE.md) · [简体中文](OPERATIONS-ZH-CN.md) · [繁體中文](OPERATIONS-ZH-TW.md)**

## 公众号和企业微信头像

查询数据库时，代理优先使用公众号（`gh_`）和企业微信联系人（`@openim`）的本地缩略图，
没有可用缩略图时使用头像链接。更新后在机器人房间发送 `sync contacts --contact-avatars`
刷新所有联系人。缓存最长保留五分钟，过期后可以重试。没有本地图片或可访问的链接时无法同步头像。

## 健康检查

单机原生代理容器默认启用自动恢复。连续至少三次查询微信登录状态无响应，
且首尾相隔至少 60 秒时，代理以代码 75 退出。Docker 通过
`restart: unless-stopped` 重启代理、Wine 和微信，桥接继续运行。
有效响应（包括已退出）或超过三分钟的查询间隔会重置计数。没有查询就不会自动重启。

代理持久工作目录中的 `.hook-restart` 防止反复重启。至少经过 30 分钟且
连续收到有效响应至少两分钟后才会解除。无法创建该文件时也不会重启。
如出现 `Hook restart suppressed`，请检查代理日志。重启后可能需要手机确认。
在 `agent-config.yaml` 中设置 `hook_recovery: false` 并重启代理即可关闭。

如果 `ping` 显示登录状态未知，说明状态查询失败。重启代理前请保存两个服务的日志。
恢复连接后再次发送 `ping`，确认微信已退出后再发送 `login`。

1. 确认两个容器均在运行且没有重启循环。
2. 检查近期日志中的 WebSocket、WCF 或登录错误。
3. 在机器人房间执行 `!wechat ping`。
4. 重启后，各发送一条双向测试消息。

进程正在运行并不能证明微信会话或接收通道正常。

```sh
docker compose ps
docker compose logs --tail=100 matrix-wechat agent
docker inspect -f 'status={{.State.Status}} restarts={{.RestartCount}}' CONTAINER
```

## 恢复登录

若微信已退出，执行 `!wechat login`。代理会恢复已记住的账号，并在需要时提示
用户在手机上确认。新会话会在 Matrix 中收到二维码。仅当自动流程失败或客户端
需要手动恢复时，才执行 `docker compose --profile recovery up -d recovery`
启动仅绑定到回环地址的 noVNC 控制台，并在完成后停止它。

## 代理运行时回退

原生 Linux Python 是默认模式（`AGENT_RUNTIME=native`）。如果回归仅影响该模式，
请在 `.env` 中设置 `AGENT_RUNTIME=windows`，并只重新创建代理。不要删除 Wine 卷。
切换后检查 WCF 启动、`!wechat ping`、二维码/手机确认，以及双向各一条消息。

## 更新与回滚

1. 备份当前状态并记录正在运行的镜像 ID。
2. 执行自动化测试和隔离集成测试。
3. 构建候选镜像，不删除当前卷。
4. 每次只替换一个服务。
5. 验证登录、文本、媒体和持久化；失败时回滚。

不要单独升级微信或 WeChatFerry。

## 备份

停止两个容器，并备份 `data/bridge`、`data/agent`、`agent-config.yaml` 和命名的
Wine 卷。备份包含令牌、消息和账号数据，应加密、限制访问，并在隔离主机上测试恢复。

## 安全

- 将 Appservice 端口限制到 homeserver 网络；
- 不要将 WCF、代理 WebSocket、VNC 或 noVNC 暴露到公共网络；
- 保护 Appservice 令牌、代理密钥和 Wine 数据；
- 使用专用微信账号并避免批量消息。

## Matrix 加密

新门户和管理房间必须同时启用 `bridge.encryption.allow` 与
`bridge.encryption.default`。若在未启用 `allow` 时设置 `default` 或 `require`，
配置会被拒绝。

加密只保护 Matrix 到桥接端这一段。桥接必须解密消息才能转换并发送到微信，因此
应将桥接数据库与其加密密钥一起备份。

设置 `bridge.migrate_existing_to_encryption: true` 后，已知的管理、私聊和群聊房间
会在启动时迁移。桥接机器人会先加入私有门户。只有成功设置加密状态后，数据库才会
将房间标记为已加密。迁移可重复执行，并按房间记录失败。加密状态事件一旦设置便无法移除。

对于现有单机安装，`deploy/single-host/enable-encryption.py` 会启用加密支持，并将其
设为新旧房间的默认值。工具会一次性创建 `config.yaml.before-e2ee` 回滚副本，并以
原子方式写入。
