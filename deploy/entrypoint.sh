#!/usr/bin/env bash
# TraceRAG 8.0 容器入口：等数据库 -> 建表 -> 启动主服务
set -e
cd /app

echo "[1/3] 等待 MySQL 就绪 ..."
python - <<'PY'
import os, socket, sys, time
host = os.getenv("MYSQL_HOST", "mysql")
port = int(os.getenv("MYSQL_PORT", "3306"))
for _ in range(90):
    try:
        with socket.create_connection((host, port), timeout=3):
            print(f"MySQL {host}:{port} 已就绪")
            break
    except OSError:
        time.sleep(2)
else:
    sys.exit(f"连接 MySQL 失败：{host}:{port}")
PY

echo "[2/3] 初始化数据表 ..."
python -m server.db.create_all_models || echo "建表跳过（表可能已存在），继续启动"

echo "[3/3] 启动 TraceRAG ..."
exec python startup.py