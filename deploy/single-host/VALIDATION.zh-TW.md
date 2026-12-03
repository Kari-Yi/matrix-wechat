# 驗證

**[English](VALIDATION.md) · [Deutsch](VALIDATION.de.md) · [简体中文](VALIDATION.zh-CN.md) · [繁體中文](VALIDATION.zh-TW.md)**

## 自動化檢查

- 使用 `-tags goolm` 的完整 Go 測試
- 代理協定、身分、媒體與 QR Code 登入迴歸測試
- 單機設定、靜默安裝與 WCF 修補測試
- 兩個 Compose 部署均可成功解析
- 部署 Shell 指令碼語法檢查

## 已完成的實際檢查

- 微信 3.9.12.51 與 WeChatFerry 39.5.2 在 Wine 下執行
- Matrix → 微信文字和 PNG
- 微信 → Matrix 文字、JPEG、PDF 與語音訊息
- 下載的 Matrix 媒體具有預期 MIME 類型與檔案簽章
- 無人值守首次安裝成功進入 Matrix QR Code 登入流程
- QR Code 登入和已記住帳號的手機確認成功
- 新舊橋接房間均啟用到橋接端的加密
- 聯絡人和群聊名稱、頭像同步至既有入口
- 僅重新啟動橋接服務後自動重新連線並完成新的雙向測試
- 橋接資料庫線上備份與隔離 SQLite 復原通過完整性檢查

## 剩餘維運檢查

- 停止、複製完整 Wine Volume，並在隔離主機上復原
- 主機冷啟動後重新測試登入與訊息
- 長期監控記憶體峰值和磁碟成長
- 擴大群聊、提及、撤回與 Double Puppeting 測試涵蓋範圍
- 實際測試完整貼圖檔案與預覽圖降級流程

此部署用於一個 Matrix 擁有者與一個專用微信帳號的受控環境。必須保留回復路徑，
請勿將自動化檢查視為上述明確待辦功能的實際證據。
