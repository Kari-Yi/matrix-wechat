# WeChatFerry 代理

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

此 Python 代理将 Go 桥接连接到 WeChatFerry 39.5.2 和微信 3.9.12.51，
取代原项目中过时的 ComWeChatRobot 代理。

受支持的部署位于 [`../deploy/single-host`](../deploy/single-host)。默认情况下，
此 Python 代理原生运行在 Linux 上，而微信与 WeChatFerry 注入组件仍运行在 Wine 下。
持久化卷保存微信安装与账号配置，不保存原生 Python 环境。可通过
`AGENT_RUNTIME=windows` 使用 Windows Python 兼容回退。当 Matrix 用户执行
`!wechat login` 时，代理会
恢复已记住的账号，并提示所需的手机确认。对于新会话，代理从 WeChatFerry 获取登录
信息，将二维码渲染为 PNG 并返回 Matrix。

## 直接在 Windows 上开发

1. 安装固定版本的微信与 64 位 Python 3.12。
2. 安装 `requirements.txt`。
3. 将 `config.example.yaml` 复制为已被 Git 忽略的本地配置。
4. 启动 `python agent.py -c config.yaml`。
5. 在 Matrix 机器人房间执行 `!wechat login`。

Linux 镜像使用 `requirements-native.txt`，其中不包含仅用于代码生成的 gRPC
工具。Windows 直接开发与兼容回退仍使用 `requirements.txt`。

## 测试

```sh
python -m unittest discover -s tests -v
```

## 限制

- 一个代理实例面向一个 Matrix 用户和一个微信账号。
- 直接在微信界面中输入的消息会与其他自回显一起被过滤。
- 当微信完整 CDN 文件不可用时，收到的商店表情可能降级为静态预览图。
- 发送到微信的回复降级为文本；发出的视频降级为文件。
- 尚未实现群管理和在线状态。
- WeChatFerry 与版本严格相关且基于 Hook；单独升级任一组件可能导致代理失效或
  给账号带来风险。
