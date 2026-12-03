# Linux VM：Synapse + matrix-wechat 測試堆疊

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

這是橋接的測試/部署環境（Docker Compose：Synapse + 橋接）。此目錄應與橋接儲存庫
一起傳輸至虛擬機器。

## 傳輸至虛擬機器

從工作站的儲存庫根目錄執行：

```powershell
tar -a -cf matrix-wechat-src.zip --exclude=matrix-wechat/.git --exclude='*.exe' matrix-wechat
scp matrix-wechat-src.zip USER@VM_IP:~/
scp docker-compose.yml bridge-config.yaml.template homeserver.yaml.template log.config setup.sh USER@VM_IP:~/
```

在虛擬機器上執行：

```bash
sudo apt-get update && sudo apt-get install -y unzip
mkdir -p ~/wechat-test && mv matrix-wechat-src.zip wechat-test/
cd ~/wechat-test && unzip -q matrix-wechat-src.zip
mkdir -p deploy/linux-vm
mv -t deploy/linux-vm docker-compose.yml bridge-config.yaml.template homeserver.yaml.template log.config setup.sh
chmod +x deploy/linux-vm/setup.sh
deploy/linux-vm/setup.sh
```

Compose 檔案使用建置內容 `../../matrix-wechat`，因此必須保留目錄結構
`~/wechat-test/deploy/linux-vm/` 與 `~/wechat-test/matrix-wechat/`。

## setup.sh 的作用

1. 在需要時安裝 Docker Engine 與 Compose 外掛程式；
2. 產生橋接 `listen_secret` 和 Synapse 共用密鑰；
3. 從範本產生 `data/bridge/config.yaml` 與 `data/synapse/homeserver.yaml`；
4. 建置橋接映像檔，並啟動一次以產生 `registration.yaml`（機器人
   `@wechatbot:SERVER`，虛擬使用者命名空間 `@_wechat_.*:SERVER`）；
5. 將 `registration.yaml` 複製至 Synapse 設定，機器人名稱必須一致（issue #33）；
6. 啟動測試堆疊、等待 Synapse，並建立管理員 `@admin:SERVER`；
7. 輸出獨立代理所需的憑證與橋接密鑰。

## 常用命令

```bash
docker compose logs -f matrix-wechat
docker compose logs -f synapse
docker compose restart matrix-wechat
docker compose down
```

## 自動基礎設施檢查（I1–I7）

執行 `setup.sh` 後，使用最後輸出的管理員密碼：

```bash
python3 deploy/linux-vm/e2e-check.py <ADMIN_PASSWORD> [wechat.test]
```

檢查 Synapse 健康狀態、機器人私聊以及橋接/代理請求路徑。真實 QR Code 登入於單機部署中
驗證，而不是在此模擬代理中驗證。

僅限虛擬機器本機測試的用戶端 API：

```bash
ssh -L 8008:127.0.0.1:8008 USER@VM_IP
```

## 健康檢查

- **Appservice ping（issues #33/#31）：**橋接日誌不得出現
  “Homeserver -> bridge connection is not working”；Synapse 必須能在 Docker 網路中存取
  `http://matrix-wechat:17778`。
- **代理連線：**Linux/Wine 代理連線後，橋接會記錄 WebSocket 連線；在管理房間執行
  `!wechat is-login` 可回傳微信用戶端登入狀態。

## Double Puppeting 測試（T15）

標準 Synapse 不包含 devture/shared-secret-auth，因此 `login_shared_secret_map` 不適用。
先取得 Token，再使用 `login-matrix`：

```bash
TOKEN=$(curl -s -XPOST http://127.0.0.1:8008/_matrix/client/v3/login \
  -H 'Content-Type: application/json' \
  -d '{"type":"m.login.password","identifier":{"type":"m.user","user":"admin"},"password":"<ADMIN_PASS>","initial_device_display_name":"bridge-test"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
```

接著在橋接管理房間執行 `!wechat login-matrix $TOKEN`。
