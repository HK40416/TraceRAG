#!/usr/bin/env bash
# 一键启动 / 更新 TraceRAG（首次会构建镜像，约 10~25 分钟）
set -e
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  cp deploy/env.example .env
  echo "已生成 .env，请先编辑 .env 填写 DEEPSEEK_API_KEY，再重新执行本脚本"
  exit 0
fi

docker compose up -d --build
echo "等待服务启动（首次约 60~120 秒）..."
for i in $(seq 1 60); do
  if curl -fsS http://127.0.0.1/api/llm_model/list_running_models >/dev/null 2>&1; then
    echo "已就绪：http://$(curl -s https://ipv4.icanhazip.com || echo 服务器公网IP)"
    exit 0
  fi
  sleep 3
done
echo "健康检查未通过，查看日志：docker compose logs -f app"
exit 1