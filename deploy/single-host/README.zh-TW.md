# Linux 單機部署

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

選用的[文字歷史補匯入](../../agent-python/README.zh-TW.md#實驗性文字歷史補匯入)在 `agent-config.yaml` 中設定，預設關閉。

此部署在一臺 x86_64 Linux 主機上執行 Matrix Appservice 與拆分式 Linux/Wine
微信代理。Python 預設原生執行於 Linux；只有固定版本的微信用戶端與注入元件
繼續在 Wine 下執行。部署使用既有 Matrix homeserver。

## 需求

- Docker Engine 與 Compose v2
- Python 3、PyYAML、`curl`、`sha256sum`、`unzip` 和 `sudo`
- 可透過 HTTPS 存取固定相依套件和 homeserver
- homeserver 可存取 TCP 17778，且該連接埠僅限相應網路

## 準備

在此目錄執行：

```sh
bash setup.sh example.org https://matrix.example.org \
  http://BRIDGE_LAN_IP:17778 @owner:example.org
```

命令會下載相符的微信、WeChatFerry 和 Python 檔案，顯示 WeChatFerry SDK
免責聲明並要求一次性確認，記錄校驗碼，只產生一次憑證，建置兩個映像檔並建立
`data/bridge/registration.yaml`。確認記錄、產生的設定和下載檔案僅保留於本機，
且已被 Git 忽略。

將註冊檔安裝至 homeserver，在 `app_service_config_files` 中加入其伺服器端路徑，
驗證 homeserver 設定，然後只重新啟動 homeserver 服務。請勿註冊兩個使用相同機器人或
虛擬使用者命名空間的 Appservice。

## 啟動與登入

```sh
docker compose up -d
docker compose ps
```

首次啟動時，代理會在持久化 Wine Volume 中靜默安裝微信。接著由已設定的擁有者傳訊息給
`@wechatbot:example.org`：

```text
!wechat login
```

對於已記住的帳號，代理會按下本機登入按鈕，機器人在需要時提示手機確認。對於
新工作階段，掃描機器人傳送的 QR Code。接著執行 `!wechat ping`，並測試雙向文字和媒體。

預設的 `AGENT_RUNTIME=native` 避免在 Wine 中再執行一套 Python。需要回復時，
在 `.env` 中設定 `AGENT_RUNTIME=windows`，並只重新建立 `agent`。兩種模式使用
同一個持久化 Wine Volume，切換模式不會刪除微信設定。

新安裝會為新建微信入口和管理房間啟用 Matrix 到橋接端的加密。橋接端終止 Matrix
加密，並以明文處理訊息後轉送至微信。對於既有安裝，明確設定
`bridge.migrate_existing_to_encryption` 還會遷移已知的管理、私聊和群聊房間。
Matrix 房間加密一旦啟用便無法撤銷，因此應先備份並驗證。

noVNC 僅在選用的復原容器中執行。僅在診斷時啟動該容器並建立通道：

```sh
docker compose --profile recovery up -d recovery
ssh -L 6080:127.0.0.1:6080 USER@BRIDGE_LAN_IP
```

開啟 `http://127.0.0.1:6080/vnc.html`。請勿公開 5900 或 6080 連接埠。
完成後執行 `docker compose --profile recovery stop recovery` 停止復原容器。

## 維運與備份

```sh
docker compose logs --tail=100 -f
docker compose restart matrix-wechat
docker compose restart agent
docker compose down
```

每次只重新建立一個服務。正常維護時不要執行 `docker compose down -v`，它會刪除
Wine 設定。停止兩個容器後，備份 `data/bridge`、`data/agent`、`agent-config.yaml`
和命名的 Wine Volume。備份包含敏感帳號資料，應安全保存並測試復原。

部署只公開 Appservice HTTP 連接埠。代理 WebSocket 與 WCF 連接埠保留於 Compose 網路中。
將 Appservice 連接埠綁定至橋接主機的 LAN 位址，或使用等效防火牆規則限制存取。

另見 [`VALIDATION.md`](VALIDATION.md) 與
[`../../docs/OPERATIONS-ZH-TW.md`](../../docs/OPERATIONS-ZH-TW.md)。
