# WeChatFerry 代理

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

此 Python 代理將 Go 橋接連線至 WeChatFerry 39.5.2 和微信 3.9.12.51，
取代原專案中過時的 ComWeChatRobot 代理。

受支援的部署位於 [`../deploy/single-host`](../deploy/single-host)。預設情況下，
此 Python 代理原生執行於 Linux，而微信與 WeChatFerry 注入元件仍在 Wine 下執行。
持久化 Volume 儲存微信安裝與帳號設定，不儲存原生 Python 環境。可透過
`AGENT_RUNTIME=windows` 使用 Windows Python 相容性回復。當 Matrix 使用者執行
`!wechat login` 時，代理會
恢復已記住的帳號，並提示所需的手機確認。對於新工作階段，代理從 WeChatFerry 取得登入
資訊，將 QR Code 轉譯為 PNG 並傳回 Matrix。

## 直接在 Windows 上開發

1. 安裝固定版本的微信與 64 位元 Python 3.12。
2. 安裝 `requirements.txt`。
3. 將 `config.example.yaml` 複製為已被 Git 忽略的本機設定。
4. 啟動 `python agent.py -c config.yaml`。
5. 在 Matrix 機器人房間執行 `!wechat login`。

Linux 映像使用 `requirements-native.txt`，不包含僅用於程式碼產生的 gRPC
工具。Windows 直接開發與相容性回復仍使用 `requirements.txt`。

## 測試

```sh
python -m unittest discover -s tests -v
```

## 限制

- 一個代理執行個體面向一個 Matrix 使用者和一個微信帳號。
- 直接在微信介面中輸入的訊息會與其他自我回顯一起被過濾。
- 當微信完整 CDN 檔案不可用時，收到的商店貼圖可能降級為靜態預覽圖。
- 傳送至微信的回覆降級為文字；送出的影片降級為檔案。
- 尚未實作群組管理和上線狀態。
- WeChatFerry 與版本嚴格相關且以 Hook 為基礎；單獨升級任一元件可能導致代理失效或
  為帳號帶來風險。
