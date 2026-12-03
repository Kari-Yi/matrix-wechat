# 路線圖

**[English](ROADMAP.md) · [Deutsch](ROADMAP.de.md) · [简体中文](ROADMAP.zh-CN.md) · [繁體中文](ROADMAP.zh-TW.md)**

## 正式環境強化

- 驗證代理與主機冷啟動後的 QR Code 登入
- 測試停止狀態下完整 Wine Volume 的備份與隔離復原
- 增加 Matrix、WebSocket、WCF 接收與微信登入健康檢查
- 記錄並演練橋接與代理更新的回復流程
- 測量長期執行時的記憶體峰值和磁碟成長

## 相容性與功能

- 擴大群聊、提及、回覆與撤回測試涵蓋範圍
- 在目前 Synapse 上驗證 Double Puppeting
- 在 WeChatFerry 提供穩定資料時支援更多媒體格式
- 僅在隔離環境中評估更新的微信/WeChatFerry 組合

變更只有在具備自動化迴歸測試和可重複的端對端測試後，才會進入受支援路徑。
