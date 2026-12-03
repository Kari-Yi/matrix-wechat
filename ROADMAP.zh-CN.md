# 路线图

**[English](ROADMAP.md) · [Deutsch](ROADMAP.de.md) · [简体中文](ROADMAP.zh-CN.md) · [繁體中文](ROADMAP.zh-TW.md)**

## 生产加固

- 验证代理与主机冷启动后的二维码登录
- 测试停止状态下完整 Wine 卷的备份与隔离恢复
- 增加 Matrix、WebSocket、WCF 接收与微信登录健康检查
- 记录并演练桥接与代理更新的回滚流程
- 测量长期运行时的内存峰值和磁盘增长

## 兼容性与功能

- 扩大群聊、提及、回复与撤回测试覆盖
- 在当前 Synapse 上验证 Double Puppeting
- 在 WeChatFerry 提供稳定数据时支持更多媒体格式
- 仅在隔离环境中评估更新的微信/WeChatFerry 组合

更改只有在具备自动化回归测试和可重复的端到端测试后，才会进入受支持路径。
