# 参与贡献

**[English](CONTRIBUTING.md) · [Deutsch](CONTRIBUTING.de.md) · [简体中文](CONTRIBUTING.zh-CN.md) · [繁體中文](CONTRIBUTING.zh-TW.md)**

此仓库是 [`duo/matrix-wechat`](https://github.com/duo/matrix-wechat) 的维护分支。

## 开发

| 部分 | 要求 |
|---|---|
| 桥接 | Go 1.26+、CGO 和 C 编译器 |
| 代理 | Python 3.12 与 `agent-python/requirements.txt` |
| 部署 | x86_64 Linux 上的 Docker Engine 与 Compose v2 |

提交更改前运行相关检查：

```sh
CGO_ENABLED=1 go test -tags goolm ./...
python -m unittest discover -s agent-python/tests -v
python -m unittest discover -s deploy/single-host -p 'test_*.py' -v
```

## 更改与提交

- 使用简短的祈使式标题描述结果。
- 提交应足够小以便审查；实现同一完整更改的代码、测试和文档可以放在一起。
- 不要提交生成的配置、令牌、Wine 配置、下载的安装程序、测试账号或私人运维记录。
- 行为、要求或限制变化时更新公开文档。

可以使用 Conventional Commits 前缀，但不强制。欢迎签名提交；贡献者自行选择并保护密钥。

较大的更改请使用 Pull Request，并说明受影响的部署和已执行的检查。
