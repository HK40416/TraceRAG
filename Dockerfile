# TraceRAG 8.0 部署镜像（CPU 版）
# 只跑 DeepSeek 在线 API，不加载本地大模型，因此不需要 CUDA / 显卡
FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    TMPDIR=/app/tmp \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=180 \
    TZ=Asia/Shanghai

# 系统依赖：编译工具 + OpenCV/onnxruntime 需要的运行库
RUN set -eux; \
    if [ -f /etc/apt/sources.list.d/debian.sources ]; then \
        sed -i 's|deb.debian.org|mirrors.aliyun.com|g' /etc/apt/sources.list.d/debian.sources; \
    fi; \
    mkdir -p /app/tmp /app/logs /app/data/parse /app/knowledge_base; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        build-essential libgl1 libglib2.0-0 libgomp1 libmagic1 curl ca-certificates tzdata; \
    ln -snf /usr/share/zoneinfo/$TZ /etc/localtime; echo $TZ > /etc/timezone; \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 依赖清单（从本地已跑通的环境导出）
COPY deploy/requirements.lock.txt /app/requirements.lock.txt

# 依赖全部走本地 wheel 目录（构建零外网，服务器上 1 分钟内装完）
COPY deploy/wheels /wheels
RUN set -eux; \
    pip install --no-cache-dir --no-deps --no-index --find-links=/wheels \
        torch==2.3.0+cpu torchvision==0.18.0+cpu torchaudio==2.3.0+cpu; \
    pip install --no-cache-dir --no-deps --no-index --find-links=/wheels -r /app/requirements.lock.txt; \
    rm -rf /wheels

# 清掉 onnxruntime 的 exec-stack 标记（1.15 在新内核上会 ImportError）
RUN apt-get update && apt-get install -y --no-install-recommends patchelf \
 && find /usr/local/lib/python3.10/site-packages/onnxruntime -name '*.so*' -exec patchelf --clear-execstack {} + \
 && apt-get clean && rm -rf /var/lib/apt/lists/*

# 项目代码
COPY . /app
RUN mkdir -p /app/tmp /app/logs /app/data/parse /app/knowledge_base \
    && chmod +x /app/deploy/entrypoint.sh

EXPOSE 8000

CMD ["bash", "/app/deploy/entrypoint.sh"]