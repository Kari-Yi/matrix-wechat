# Linux 单机部署

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

可选的[文本历史补导](../../agent-python/README.zh-CN.md#实验性文本历史补导)在 `agent-config.yaml` 中配置，默认关闭。

此部署在一台 x86_64 Linux 主机上运行 Matrix Appservice 与拆分式 Linux/Wine
微信代理。Python 默认原生运行在 Linux 上；只有固定版本的微信客户端与注入组件
继续运行在 Wine 下。部署使用现有 Matrix homeserver。

## 要求

- Docker Engine 与 Compose v2
- Python 3、PyYAML、`curl`、`sha256sum`、`unzip` 和 `sudo`
- 可通过 HTTPS 访问固定依赖项和 homeserver
- homeserver 可访问 TCP 17778，且该端口仅限相应网络

## 准备

在此目录执行：

```sh
bash setup.sh example.org https://matrix.example.org \
  http://BRIDGE_LAN_IP:17778 @owner:example.org
```

命令会下载匹配的微信、WeChatFerry 和 Python 文件，显示 WeChatFerry SDK
免责声明并要求一次性确认，记录校验和，只生成一次凭据，构建两个镜像并创建
`data/bridge/registration.yaml`。确认记录、生成的配置和下载文件仅保留在本地，
且已被 Git 忽略。

将注册文件安装到 homeserver，在 `app_service_config_files` 中加入其服务器端路径，
验证 homeserver 配置，然后只重启 homeserver 服务。不要注册两个使用相同机器人或
虚拟用户命名空间的 Appservice。

## 启动与登录

```sh
docker compose up -d
docker compose ps
```

首次启动时，代理会在持久化 Wine 卷中静默安装微信。随后由已配置的所有者给
`@wechatbot:example.org` 发消息：

```text
!wechat login
```

对于已记住的账号，代理会点击本地登录按钮，机器人在需要时提示手机确认。对于
新会话，扫描机器人发送的二维码。随后执行 `!wechat ping`，并测试双向文本和媒体。

默认的 `AGENT_RUNTIME=native` 避免在 Wine 中再运行一套 Python。需要回退时，
在 `.env` 中设置 `AGENT_RUNTIME=windows`，并只重新创建 `agent`。两种模式使用
同一个持久化 Wine 卷，切换模式不会删除微信配置。

新安装会为新建微信门户和管理房间启用 Matrix 到桥接端的加密。桥接端终止 Matrix
加密，并以明文处理消息后转发到微信。对于现有安装，显式设置
`bridge.migrate_existing_to_encryption` 还会迁移已知的管理、私聊和群聊房间。
Matrix 房间加密一旦启用便无法撤销，因此应先备份并验证。

noVNC 仅在可选的恢复容器中运行。仅在诊断时启动该容器并建立隧道：

```sh
docker compose --profile recovery up -d recovery
ssh -L 6080:127.0.0.1:6080 USER@BRIDGE_LAN_IP
```

打开 `http://127.0.0.1:6080/vnc.html`。不要公开 5900 或 6080 端口。
完成后执行 `docker compose --profile recovery stop recovery` 停止恢复容器。

## 运维与备份

```sh
docker compose logs --tail=100 -f
docker compose restart matrix-wechat
docker compose restart agent
docker compose down
```

每次只重新创建一个服务。正常维护时不要执行 `docker compose down -v`，它会删除
Wine 配置。停止两个容器后，备份 `data/bridge`、`data/agent`、`agent-config.yaml`
和命名的 Wine 卷。备份包含敏感账号数据，应安全保存并测试恢复。

部署只公开 Appservice HTTP 端口。代理 WebSocket 与 WCF 端口保留在 Compose 网络中。
将 Appservice 端口绑定到桥接主机的 LAN 地址，或使用等效防火墙规则限制访问。

另见 [`VALIDATION.md`](VALIDATION.md) 与
[`../../docs/OPERATIONS-ZH-CN.md`](../../docs/OPERATIONS-ZH-CN.md)。
