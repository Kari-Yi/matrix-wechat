# 发行说明

**[English](RELEASE-NOTES-EN.md) · [Deutsch](RELEASE-NOTES-DE.md) · [简体中文](RELEASE-NOTES-ZH-CN.md) · [繁體中文](RELEASE-NOTES-ZH-TW.md)**

## 当前开发状态

- 为当前 Synapse 与 mautrix-go 现代化 Go 桥接
- 使用 WeChatFerry 39.5.2 和微信 3.9.12.51 替换过时代理
- 增加 Linux 集成环境和单机 Wine 部署
- 增加 Matrix 二维码登录、已记住账号恢复和无人值守首次安装
- 修复代理身份处理、串行化 WCF RPC 访问并加固接收启动
- 增加媒体解析和无负载确认处理
- 增加持久化日志、受限 Docker 日志和部署回归测试

## 已验证行为

- 双向文本
- Matrix → 微信图片
- 微信 → Matrix 图片、PDF 文件和语音消息
- 门户路由与仅重启桥接服务后的恢复
- 完整 Go 测试、代理测试和单机部署测试

自动化、实际通过和仍待验证的项目分别记录在
[`deploy/single-host/VALIDATION.md`](../deploy/single-host/VALIDATION.md)。
