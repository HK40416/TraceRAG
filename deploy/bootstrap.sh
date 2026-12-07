#!/usr/bin/env bash
# 服务器一次性初始化：装 Docker + compose 插件 + 配国内镜像加速
# 适用：Ubuntu 20.04/22.04、Debian 11/12（root 用户执行）
set -e

echo "==> 1/4 安装基础工具"
apt-get update -y
apt-get install -y --no-install-recommends ca-certificates curl gnupg unzip vim

echo "==> 2/4 配置 Docker 官方源的阿里云镜像"
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://mirrors.aliyun.com/docker-ce/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc || \
curl -fsSL https://mirrors.aliyun.com/docker-ce/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

if [ -f /etc/os-release ] && grep -qi ubuntu /etc/os-release; then
  REPO="https://mirrors.aliyun.com/docker-ce/linux/ubuntu"
else
  REPO="https://mirrors.aliyun.com/docker-ce/linux/debian"
fi
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] $REPO $(. /etc/os-release && echo $VERSION_CODENAME) stable" \
  > /etc/apt/sources.list.d/docker.list

apt-get update -y
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

echo "==> 3/4 配置镜像加速并启动 Docker"
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'JSON'
{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://dockerproxy.com",
    "https://hub-mirror.c.163.com"
  ],
  "log-driver": "json-file",
  "log-opts": { "max-size": "20m", "max-file": "3" }
}
JSON
systemctl enable docker
systemctl restart docker

echo "==> 4/4 创建 2G swap（内存 4G 以下强烈建议）"
if ! swapon --show | grep -q swapfile; then
  fallocate -l 2G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo
echo "Docker 安装完成：$(docker --version)"
echo "下一步：cd 到项目目录，执行  bash deploy/start.sh"