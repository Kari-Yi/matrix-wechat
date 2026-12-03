# 參與貢獻

**[English](CONTRIBUTING.md) · [Deutsch](CONTRIBUTING.de.md) · [简体中文](CONTRIBUTING.zh-CN.md) · [繁體中文](CONTRIBUTING.zh-TW.md)**

此儲存庫是 [`duo/matrix-wechat`](https://github.com/duo/matrix-wechat) 的維護分支。

## 開發

| 部分 | 需求 |
|---|---|
| 橋接 | Go 1.26+、CGO 和 C 編譯器 |
| 代理 | Python 3.12 與 `agent-python/requirements.txt` |
| 部署 | x86_64 Linux 上的 Docker Engine 與 Compose v2 |

提交變更前執行相關檢查：

```sh
CGO_ENABLED=1 go test -tags goolm ./...
python -m unittest discover -s agent-python/tests -v
python -m unittest discover -s deploy/single-host -p 'test_*.py' -v
```

## 變更與提交

- 使用簡短的祈使式標題描述結果。
- 提交應足夠小以便審查；實作同一完整變更的程式碼、測試和文件可以放在一起。
- 請勿提交產生的設定、Token、Wine 設定、下載的安裝程式、測試帳號或私人維運記錄。
- 行為、需求或限制變更時更新公開文件。

可使用 Conventional Commits 前綴，但不強制。歡迎簽署提交；貢獻者自行選擇並保護金鑰。

較大的變更請使用 Pull Request，並說明受影響的部署和已執行的檢查。
