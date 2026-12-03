# 發行說明

**[English](RELEASE-NOTES-EN.md) · [Deutsch](RELEASE-NOTES-DE.md) · [简体中文](RELEASE-NOTES-ZH-CN.md) · [繁體中文](RELEASE-NOTES-ZH-TW.md)**

## 目前開發狀態

- 為目前 Synapse 與 mautrix-go 現代化 Go 橋接
- 使用 WeChatFerry 39.5.2 和微信 3.9.12.51 取代過時代理
- 增加 Linux 整合環境和單機 Wine 部署
- 增加 Matrix QR Code 登入、已記住帳號恢復和無人值守首次安裝
- 修正代理身分處理、序列化 WCF RPC 存取並強化接收啟動
- 增加媒體解析和無負載確認處理
- 增加持久化日誌、受限 Docker 日誌和部署迴歸測試

## 已驗證行為

- 雙向文字
- Matrix → 微信圖片
- 微信 → Matrix 圖片、PDF 檔案和語音訊息
- 入口路由與僅重新啟動橋接服務後的復原
- 完整 Go 測試、代理測試和單機部署測試

自動化、實際通過和仍待驗證的項目分別記錄於
[`deploy/single-host/VALIDATION.md`](../deploy/single-host/VALIDATION.md)。
