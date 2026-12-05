# matrix-wechat

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

一個持續維護的 Matrix–WeChat 傀儡橋，基於
[mautrix-go](https://github.com/mautrix/go) 與
[WeChatFerry](https://github.com/lich0821/WeChatFerry)。

受支援的部署在同一臺 x86_64 Linux 主機上執行 Go Appservice 與拆分式
Linux/Wine 代理。Python 預設原生執行於 Linux；Wine 僅用於微信
3.9.12.51 與 WeChatFerry 39.5.2 注入元件。

## 功能

- Matrix ↔ 微信文字訊息
- Matrix → 微信：圖片、貼圖、檔案以及相容的媒體降級傳送
- 微信 → Matrix：圖片、貼圖、影片、檔案、語音、回覆、位置和撤回
- 私聊與群聊入口，並同步名稱和頭像
- 透過 Matrix 機器人傳送 QR Code，或在手機上確認已記住的帳號
- 在持久化 Wine Volume 中自動完成微信首次安裝
- 僅重新啟動橋接服務後，代理會自動重新連線
- 持久化橋接、代理與 Wine 資料

Linux/Wine 部署已完成雙向文字和媒體測試。準確的驗證記錄與待辦項目見
[`deploy/single-host/VALIDATION.md`](deploy/single-host/VALIDATION.md)，詳細相容性
基準見 [`docs/FEATURES-ZH-TW.md`](docs/FEATURES-ZH-TW.md)。

## 架構

```text
Matrix homeserver
    │ Appservice HTTP
matrix-wechat bridge (Docker)
    │ 經過驗證的內部 WebSocket
原生 Linux Python 代理 + WeChatFerry/微信 3.9.12.51（Wine/Docker）
```

WeChatFerry 與 Appservice 介面必須位於可信任網路中。單機部署不會公開 WCF
或代理 WebSocket 連接埠。

## 部署

在既有 homeserver 上依照
[`deploy/single-host/README.zh-TW.md`](deploy/single-host/README.zh-TW.md) 操作。
流程概要：

1. 產生設定、一次性確認隨附 SDK 的免責聲明並建置映像檔；
2. 在 homeserver 上註冊產生的 Appservice；
3. 啟動兩個容器；
4. 傳訊息給 `@wechatbot:<server>` 並執行 `!wechat login`；
5. 在手機上確認已記住的帳號；若微信要求重新登入，則掃描 Matrix 中的 QR Code；
6. 驗證雙向文字和媒體訊息。

noVNC 僅透過選用的回環綁定復原容器提供，不包含在一般代理映像檔中，正常安裝和登入無需使用它。
`AGENT_RUNTIME=windows` 僅作為相容性回復方案；預設使用較精簡的原生
Linux Python 執行環境。

## 開發

```sh
CGO_ENABLED=1 go test -tags goolm ./...
python -m unittest discover -s agent-python/tests -v
python -m unittest discover -s deploy/single-host -p 'test_*.py' -v
```

請勿單獨升級微信或 WeChatFerry；兩者的二進位介面與版本嚴格相關。

## 資料與密鑰

切勿提交橋接設定、Appservice Token、Matrix Access Token、代理密鑰、下載的安裝程式
或 Wine 設定資料。停止容器後備份 `data/bridge`、`data/agent`、
`agent-config.yaml` 和 Wine Volume。

## 限制與風險

- 這是非官方、以 Hook 為基礎的整合，可能違反微信規則。請使用專用帳號，並避免
  批次或自動傳送訊息。
- 主機或代理重新啟動後，可能需要重新掃碼或在手機上確認。
- 群聊行為、撤回處理和 Double Puppeting 仍需更廣泛的實際測試。
- 每臺正式環境主機都應測試完整 Wine Volume 的復原流程。

本專案與騰訊或微信無關，也不提供任何保證。專案不會重新散布專有的微信用戶端；
部署腳本會從對應的上游發行版本下載固定版本的安裝程式。

## 更多文件

- [`docs/OPERATIONS-ZH-TW.md`](docs/OPERATIONS-ZH-TW.md)
- [`docs/FEATURES-ZH-TW.md`](docs/FEATURES-ZH-TW.md)
- [`CONTRIBUTING.md`](CONTRIBUTING.md)
- [`ROADMAP.md`](ROADMAP.md)

授權條款：AGPL-3.0，與上游橋接專案一致。
