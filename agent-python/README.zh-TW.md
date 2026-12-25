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

若 `ping` 回傳 `RECEPTION_PENDING`，微信已回報登入，但代理仍在等待帳號 ID 或尚未成功啟用訊息接收。代理會自動重試。請稍後再次傳送 `ping`，然後用一則新收到的文字訊息確認傳遞。

## 直接在 Windows 上開發

1. 安裝固定版本的微信與 64 位元 Python 3.12。
2. 安裝 `requirements.txt`。
3. 將 `config.example.yaml` 複製為已被 Git 忽略的本機設定。
4. 啟動 `python agent.py -c config.yaml`。
5. 在 Matrix 機器人房間執行 `!wechat login`。

Linux 映像使用 `requirements-native.txt`，不包含僅用於程式碼產生的 gRPC
工具。Windows 直接開發與相容性回復仍使用 `requirements.txt`。

## 實驗性文字歷史補匯入

預設關閉。在代理設定檔（單機部署為
`deploy/single-host/agent-config.yaml`）中加入：

```yaml
backfill:
  enabled: true
  quotes: false
  images: false
  days: 7
  batch: 100
```

然後僅重新啟動代理。微信登入且代理已連線並對應至 Matrix 使用者後，
透過現有 Hook 連線讀取本機 `MSG*.db`，補匯入最近 7 天收到的純文字。
`days` 限制為 1–30；`batch` 限制為每個資料庫每輪 1–200 筆，
輪次間隔至少 5 秒。群組訊息必須包含可識別的傳送者前綴。
不匯入已傳送訊息、影片、語音及其他類型，也不從手機或雲端下載歷史；
訊息必須已儲存在目前的桌面用戶端中。

設為 `quotes: true` 可額外匯入收到的文字引用回覆（類型 49，子類型 57）。
代理讀取 `StrContent` 中的 XML 或 `CompressContent` 中的 LZ4 資料區塊。
引用必須包含原文和有效的訊息 ID。若 Matrix 中缺少原訊息，回覆可能顯示為純文字。
`quotes_parsed` 統計已識別的回覆（包括快取命中），`quotes_skipped` 統計略過的候選訊息。
若資料庫沒有子類型欄位，略過引用回覆。

啟用 `images: true` 前請更新橋接和代理，舊版橋接無法確認圖片。
僅處理收到且大小不超過 8 MiB 的圖片（類型 3）。`BytesExtra` 必須能比對到
目前帳號本機 `FileStorage/MsgAttach` 下唯一的圖片路徑，群組訊息需要傳送者前綴。
每輪最多傳送一張。讀取檔案前先檢查快取，讀取後刪除暫存副本。時間範圍內會重試缺少的檔案。
快取無法使用時暫停圖片補匯入。`images_cached`、`images_pushed` 和 `images_skipped`
分別統計已確認、已傳送和略過的圖片。不會取代既有的 Matrix 事件對應紀錄。

代理日誌中的 `source=history type=text reply=True` 表示補匯入的引用回覆，
`source=live` 表示即時事件。此日誌僅確認 WebSocket 傳送成功。
請在 Element 中檢查回覆能否跳轉到原訊息。

每輪結束五分鐘後，代理會重新掃描時間範圍，以尋找延遲同步的訊息。
橋接僅在資料庫中查到傳送成功的 Matrix 事件對應紀錄後才確認文字，重複訊息亦同。
請保留橋接資料庫。若在傳送成功後、儲存對應紀錄前當機，仍可能產生重複訊息。

代理重新啟動後會略過已確認的訊息。工作目錄中的 `backfill.sqlite3` 僅儲存微信帳號、
Matrix 使用者、聊天室、傳送者和訊息的 ID 以及時間戳記，不儲存內文。
補匯執行時每小時清除超過 30 天的紀錄。若未收到確認（包括使用舊版橋接）
或快取無法使用，代理會在設定的時間範圍內重送文字。微信歷史紀錄僅供讀取。

保留原始時間戳，但歷史訊息作為新的 Matrix 事件傳送，可能觸發通知；
不保證插入原始時間軸位置或跨資料庫的全域順序。
設定 `enabled: false` 並重新啟動代理可停止補匯入，不會刪除已匯入事件。
`Text history paused` 會在等待原因改變時記錄所缺條件（橋接連線、Matrix 使用者、
微信登入或帳號 ID）。`Text history pass complete` 中的 `cached` 表示略過的已確認
訊息數，`pushed` 表示傳送到橋接的訊息數，均包含圖片。新確認另記為
`Saved … history confirmations`。沒有傳送訊息時，只有 `cached` 大於零才能證明快取命中。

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
