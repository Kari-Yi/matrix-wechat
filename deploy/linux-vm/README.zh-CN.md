# Linux VM：Synapse + matrix-wechat 测试栈

**[English](README.md) · [Deutsch](README.de.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md)**

这是桥接的测试/部署环境（Docker Compose：Synapse + 桥接）。此目录应与桥接仓库
一起传输到虚拟机。

## 传输到虚拟机

从工作站的仓库根目录执行：

```powershell
tar -a -cf matrix-wechat-src.zip --exclude=matrix-wechat/.git --exclude='*.exe' matrix-wechat
scp matrix-wechat-src.zip USER@VM_IP:~/
scp docker-compose.yml bridge-config.yaml.template homeserver.yaml.template log.config setup.sh USER@VM_IP:~/
```

在虚拟机上执行：

```bash
sudo apt-get update && sudo apt-get install -y unzip
mkdir -p ~/wechat-test && mv matrix-wechat-src.zip wechat-test/
cd ~/wechat-test && unzip -q matrix-wechat-src.zip
mkdir -p deploy/linux-vm
mv -t deploy/linux-vm docker-compose.yml bridge-config.yaml.template homeserver.yaml.template log.config setup.sh
chmod +x deploy/linux-vm/setup.sh
deploy/linux-vm/setup.sh
```

Compose 文件使用构建上下文 `../../matrix-wechat`，因此必须保留目录结构
`~/wechat-test/deploy/linux-vm/` 与 `~/wechat-test/matrix-wechat/`。

## setup.sh 的作用

1. 在需要时安装 Docker Engine 与 Compose 插件；
2. 生成桥接 `listen_secret` 和 Synapse 共享密钥；
3. 从模板生成 `data/bridge/config.yaml` 与 `data/synapse/homeserver.yaml`；
4. 构建桥接镜像，并启动一次以生成 `registration.yaml`（机器人
   `@wechatbot:SERVER`，虚拟用户命名空间 `@_wechat_.*:SERVER`）；
5. 将 `registration.yaml` 复制到 Synapse 配置，机器人名称必须一致（issue #33）；
6. 启动测试栈、等待 Synapse，并创建管理员 `@admin:SERVER`；
7. 输出独立代理需要的凭据与桥接密钥。

## 常用命令

```bash
docker compose logs -f matrix-wechat
docker compose logs -f synapse
docker compose restart matrix-wechat
docker compose down
```

## 自动基础设施检查（I1–I7）

执行 `setup.sh` 后，使用最后输出的管理员密码：

```bash
python3 deploy/linux-vm/e2e-check.py <ADMIN_PASSWORD> [wechat.test]
```

检查 Synapse 健康状态、机器人私聊以及桥接/代理请求路径。真实二维码登录在单机部署中
验证，而不是在此模拟代理中验证。

仅限虚拟机本地测试的客户端 API：

```bash
ssh -L 8008:127.0.0.1:8008 USER@VM_IP
```

## 健康检查

- **Appservice ping（issues #33/#31）：**桥接日志不得出现
  “Homeserver -> bridge connection is not working”；Synapse 必须能在 Docker 网络中访问
  `http://matrix-wechat:17778`。
- **代理连接：**Linux/Wine 代理连接后，桥接会记录 WebSocket 连接；在管理房间执行
  `!wechat is-login` 可返回微信客户端登录状态。

## Double Puppeting 测试（T15）

标准 Synapse 不包含 devture/shared-secret-auth，因此 `login_shared_secret_map` 不适用。
先获取令牌，再使用 `login-matrix`：

```bash
TOKEN=$(curl -s -XPOST http://127.0.0.1:8008/_matrix/client/v3/login \
  -H 'Content-Type: application/json' \
  -d '{"type":"m.login.password","identifier":{"type":"m.user","user":"admin"},"password":"<ADMIN_PASS>","initial_device_display_name":"bridge-test"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
```

随后在桥接管理房间执行 `!wechat login-matrix $TOKEN`。
