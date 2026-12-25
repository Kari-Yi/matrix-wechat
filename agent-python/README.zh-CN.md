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

若 `ping` 返回 `RECEPTION_PENDING`，微信已报告登录，但代理仍在等待账号 ID 或尚未成功启用消息接收。代理会自动重试。请稍后再次发送 `ping`，然后用一条新收到的文本消息验证投递。

## 直接在 Windows 上开发

1. 安装固定版本的微信与 64 位 Python 3.12。
2. 安装 `requirements.txt`。
3. 将 `config.example.yaml` 复制为已被 Git 忽略的本地配置。
4. 启动 `python agent.py -c config.yaml`。
5. 在 Matrix 机器人房间执行 `!wechat login`。

Linux 镜像使用 `requirements-native.txt`，其中不包含仅用于代码生成的 gRPC
工具。Windows 直接开发与兼容回退仍使用 `requirements.txt`。

## 实验性文本历史补导

默认关闭。在代理配置文件（单机部署为
`deploy/single-host/agent-config.yaml`）中添加：

```yaml
backfill:
  enabled: true
  quotes: false
  images: false
  days: 7
  batch: 100
```

然后仅重启代理。微信登录且代理已连接并映射到 Matrix 用户后，通过现有
Hook 连接读取本地 `MSG*.db`，补导最近 7 天收到的纯文本。
`days` 限制为 1–30；`batch` 限制为每个数据库每轮 1–200 条，
轮次间隔至少 5 秒。群消息必须包含可识别的发送者前缀。
不导入已发送消息、视频、语音及其他类型，也不从手机或云端下载历史；
消息必须已保存在当前桌面客户端中。

设为 `quotes: true` 可额外导入收到的文本引用回复（类型 49，子类型 57）。
代理读取 `StrContent` 中的 XML 或 `CompressContent` 中的 LZ4 数据块。
引用必须包含原文和有效的消息 ID。若 Matrix 中缺少原消息，回复可能显示为普通文本。
`quotes_parsed` 统计已识别的回复（包括缓存命中），`quotes_skipped` 统计跳过的候选消息。
若数据库没有子类型列，跳过引用回复。

启用 `images: true` 前请更新桥接和代理，旧版桥接无法确认图片。
仅处理收到的、大小不超过 8 MiB 的图片（类型 3）。`BytesExtra` 必须能匹配
当前账号本地 `FileStorage/MsgAttach` 下唯一的图片路径，群消息需要发送者前缀。
每轮最多发送一张。读取文件前先检查缓存，读取后删除临时副本。窗口内会重试缺失的文件。
缓存不可用时暂停图片补导。`images_cached`、`images_pushed` 和 `images_skipped`
分别统计已确认、已发送和跳过的图片。不会替换已有的 Matrix 事件映射。

代理日志中的 `source=history type=text reply=True` 表示补导的引用回复，
`source=live` 表示实时事件。该日志仅确认 WebSocket 发送成功。
请在 Element 中检查回复能否跳转到原消息。

每轮结束五分钟后，代理会重新扫描时间窗口，以查找延迟同步的消息。
桥接仅在数据库中查到成功发送的 Matrix 事件映射后才确认文本，重复消息也一样。
请保留桥接数据库。若在发送成功后、保存映射前崩溃，仍可能产生重复消息。

代理重启后会跳过已确认的消息。工作目录中的 `backfill.sqlite3` 仅保存微信账号、
Matrix 用户、会话、发送者和消息的 ID 以及时间戳，不保存正文。
补导运行时每小时清理超过 30 天的记录。若未收到确认（包括使用旧版桥接）
或缓存不可用，代理会在设定的时间窗口内重发文本。微信历史记录仅供读取。

保留原始时间戳，但历史消息作为新的 Matrix 事件发送，可能触发通知；
不保证插入原始时间线位置或跨数据库的全局顺序。
设置 `enabled: false` 并重启代理可停止补导，不会删除已导入事件。
`Text history paused` 在等待原因变化时记录所缺条件（桥接连接、Matrix 用户、
微信登录或账号 ID）。`Text history pass complete` 中的 `cached` 表示跳过的已确认
消息数，`pushed` 表示发送到桥接的消息数，均包含图片。新确认单独记录为
`Saved … history confirmations`。没有发送消息时，只有 `cached` 大于零才能证明命中缓存。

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
