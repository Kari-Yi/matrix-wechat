# matrix-wechat

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

一个持续维护的 Matrix–WeChat 傀儡桥，基于
[mautrix-go](https://github.com/mautrix/go) 和
[WeChatFerry](https://github.com/lich0821/WeChatFerry)。

受支持的部署在同一台 x86_64 Linux 主机上运行 Go Appservice 与拆分式
Linux/Wine 代理。Python 默认原生运行在 Linux 上；Wine 仅用于微信
3.9.12.51 与 WeChatFerry 39.5.2 注入组件。

## 功能

- Matrix ↔ 微信文本消息
- Matrix → 微信：图片、表情、文件以及兼容的媒体降级发送
- 微信 → Matrix：图片、表情、视频、文件、语音、回复、位置和撤回
- 私聊与群聊门户，并同步名称和头像
- 通过 Matrix 机器人发送二维码，或在手机上确认已记住的账号
- 在持久化 Wine 卷中自动完成微信首次安装
- 仅重启桥接服务后，代理会自动重连
- 持久化桥接、代理与 Wine 数据

Linux/Wine 部署已经完成双向文本和媒体测试。准确的验证记录与待办项见
[`deploy/single-host/VALIDATION.md`](deploy/single-host/VALIDATION.md)，详细兼容性
基线见 [`docs/FEATURES-ZH-CN.md`](docs/FEATURES-ZH-CN.md)。

## 架构

```text
Matrix homeserver
    │ Appservice HTTP
matrix-wechat bridge (Docker)
    │ 经过认证的内部 WebSocket
原生 Linux Python 代理 + WeChatFerry/微信 3.9.12.51（Wine/Docker）
```

WeChatFerry 与 Appservice 接口必须位于可信网络中。单机部署不会公开 WCF
或代理 WebSocket 端口。

## 部署

在已有 homeserver 上按照
[`deploy/single-host/README.zh-CN.md`](deploy/single-host/README.zh-CN.md) 操作。
流程概览：

1. 生成配置、一次性确认随附 SDK 的免责声明并构建镜像；
2. 在 homeserver 上注册生成的 Appservice；
3. 启动两个容器；
4. 给 `@wechatbot:<server>` 发消息并执行 `!wechat login`；
5. 在手机上确认已记住的账号；若微信要求重新登录，则扫描 Matrix 中的二维码；
6. 验证双向文本和媒体消息。

noVNC 仅通过可选的回环绑定恢复容器提供，不包含在常规代理镜像中，正常安装和登录无需使用它。
`AGENT_RUNTIME=windows` 只作为兼容性回退；默认使用更精简的原生 Linux
Python 运行时。

## 开发

```sh
CGO_ENABLED=1 go test -tags goolm ./...
python -m unittest discover -s agent-python/tests -v
python -m unittest discover -s deploy/single-host -p 'test_*.py' -v
```

不要单独升级微信或 WeChatFerry；两者的二进制接口与版本严格相关。

## 数据与密钥

切勿提交桥接配置、Appservice 令牌、Matrix 访问令牌、代理密钥、下载的安装程序
或 Wine 配置数据。停止容器后备份 `data/bridge`、`data/agent`、
`agent-config.yaml` 和 Wine 卷。

## 限制与风险

- 这是非官方、基于 Hook 的集成，可能违反微信规则。请使用专用账号，并避免
  批量或自动发送消息。
- 主机或代理重启后，可能需要重新扫码或在手机上确认。
- 群聊行为、撤回处理和 Double Puppeting 仍需更广泛的实际测试。
- 每台生产主机都应测试完整 Wine 卷的恢复流程。

本项目与腾讯或微信无关，也不提供任何担保。项目不会重新分发专有的微信客户端；
部署脚本会从对应的上游发行版下载固定版本的安装程序。

## 更多文档

- [`docs/OPERATIONS-ZH-CN.md`](docs/OPERATIONS-ZH-CN.md)
- [`docs/FEATURES-ZH-CN.md`](docs/FEATURES-ZH-CN.md)
- [`CONTRIBUTING.md`](CONTRIBUTING.md)
- [`ROADMAP.md`](ROADMAP.md)

许可证：AGPL-3.0，与上游桥接项目一致。
