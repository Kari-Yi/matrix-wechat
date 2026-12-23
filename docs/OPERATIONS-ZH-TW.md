# 維運

新收到的微信語音訊息會加上 Matrix 語音標記，分析成功時也會附上時長和波形。顯示方式取決於用戶端。已傳送至 Matrix 的音訊檔案維持不變。

**[English](OPERATIONS-EN.md) · [Deutsch](OPERATIONS-DE.md) · [简体中文](OPERATIONS-ZH-CN.md) · [繁體中文](OPERATIONS-ZH-TW.md)**

## 公眾號和企業微信頭像

查詢資料庫時，代理優先使用公眾號（`gh_`）和企業微信聯絡人（`@openim`）的本機縮圖，
沒有可用縮圖時使用頭像連結。更新後在機器人房間傳送 `sync contacts --contact-avatars`
更新所有聯絡人。快取最長保留五分鐘，到期後可以重試。沒有本機圖片或可存取的連結時無法同步頭像。

## 健康檢查

單機原生代理容器預設啟用自動復原。連續至少三次查詢微信登入狀態無回應，
且首尾相隔至少 60 秒時，代理以代碼 75 結束。Docker 透過
`restart: unless-stopped` 重新啟動代理、Wine 和微信，橋接繼續運作。
有效回應（包括已登出）或超過三分鐘的查詢間隔會重設計數。沒有查詢就不會自動重啟。

代理持久工作目錄中的 `.hook-restart` 防止反覆重啟。至少經過 30 分鐘且
連續收到有效回應至少兩分鐘後才會解除。無法建立該檔案時也不會重啟。
若出現 `Hook restart suppressed`，請檢查代理日誌。重啟後可能需要手機確認。
在 `agent-config.yaml` 中設定 `hook_recovery: false` 並重新啟動代理即可關閉。

若 `ping` 顯示登入狀態未知，表示狀態查詢失敗。重新啟動代理前請保留兩個服務的日誌。
恢復連線後再次傳送 `ping`，確認微信已登出後再傳送 `login`。

1. 確認兩個容器均在執行且沒有重新啟動循環。
2. 檢查近期日誌中的 WebSocket、WCF 或登入錯誤。
3. 在機器人房間執行 `!wechat ping`。
4. 重新啟動後，各傳送一則雙向測試訊息。

處理程序正在執行並不能證明微信工作階段或接收通道正常。

```sh
docker compose ps
docker compose logs --tail=100 matrix-wechat agent
docker inspect -f 'status={{.State.Status}} restarts={{.RestartCount}}' CONTAINER
```

## 復原登入

若微信已登出，執行 `!wechat login`。代理會恢復已記住的帳號，並在需要時提示
使用者於手機上確認。新工作階段會在 Matrix 中收到 QR Code。僅當自動流程失敗或
用戶端需要手動復原時，才執行 `docker compose --profile recovery up -d recovery`
啟動只綁定至回環位址的 noVNC 主控台，並在完成後停止它。

## 代理執行環境回復

原生 Linux Python 是預設模式（`AGENT_RUNTIME=native`）。若回歸只影響此模式，
請在 `.env` 中設定 `AGENT_RUNTIME=windows`，並只重新建立代理。不要刪除 Wine
Volume。切換後檢查 WCF 啟動、`!wechat ping`、QR Code/手機確認，以及雙向各一則訊息。

## 更新與回復

1. 備份目前狀態並記錄執行中的映像檔 ID。
2. 執行自動化測試和隔離整合測試。
3. 建置候選映像檔，不刪除目前的 Volume。
4. 每次只替換一個服務。
5. 驗證登入、文字、媒體和持久化；失敗時回復。

請勿單獨升級微信或 WeChatFerry。

## 備份

停止兩個容器，並備份 `data/bridge`、`data/agent`、`agent-config.yaml` 和命名的
Wine Volume。備份包含 Token、訊息和帳號資料，應加密、限制存取，並在隔離主機上測試復原。

## 安全

- 將 Appservice 連接埠限制至 homeserver 網路；
- 不要將 WCF、代理 WebSocket、VNC 或 noVNC 暴露至公共網路；
- 保護 Appservice Token、代理密鑰和 Wine 資料；
- 使用專用微信帳號並避免批次訊息。

## Matrix 加密

新入口和管理房間必須同時啟用 `bridge.encryption.allow` 與
`bridge.encryption.default`。若在未啟用 `allow` 時設定 `default` 或 `require`，
設定會被拒絕。

加密只保護 Matrix 到橋接端這一段。橋接必須解密訊息才能轉換並傳送至微信，因此
應將橋接資料庫與其加密金鑰一起備份。

設定 `bridge.migrate_existing_to_encryption: true` 後，已知的管理、私聊和群聊房間
會在啟動時遷移。橋接機器人會先加入私有入口。只有成功設定加密狀態後，資料庫才會
將房間標記為已加密。遷移可重複執行，並按房間記錄失敗。加密狀態事件一旦設定便無法移除。

對於既有單機安裝，`deploy/single-host/enable-encryption.py` 會啟用加密支援，並將其
設為新舊房間的預設值。工具會一次性建立 `config.yaml.before-e2ee` 回復副本，並以
不可分割的方式寫入。
