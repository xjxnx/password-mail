# Account Manager

本地离线账户管理系统，FastAPI + SQLite + React 静态前端。

## 当前运行方式

服务器当前未安装 Docker，因此已使用项目内 `vendor/` 依赖运行：

```bash
cd /home/chen1/account-manager
./start.sh
```

后台进程：

```bash
cat /home/chen1/account-manager/app.pid
cat /home/chen1/account-manager/app.log
```

停止：

```bash
kill $(cat /home/chen1/account-manager/app.pid)
```

访问地址：

```text
http://192.168.5.39:18080
```

默认访问密码：

```text
password
```

## 数据位置

SQLite 数据库文件：

```text
/home/chen1/account-manager/my_accounts_data/accounts.db
```

保留该文件即可迁移和恢复数据。

## Docker 方式

安装 Docker 后可执行：

```bash
cd /home/chen1/account-manager
docker compose up -d --build
```

Docker 访问端口同样为 `18080`。

## 修改登录密码

非 Docker 当前方式：编辑 `/home/chen1/account-manager/start.sh` 中的：

```bash
APP_MASTER_PASSWORD
```

Docker 方式：编辑 `docker-compose.yml` 中的：

```yaml
APP_MASTER_PASSWORD=password
```
