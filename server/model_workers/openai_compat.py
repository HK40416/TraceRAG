"""
通用 OpenAI 兼容接口 Worker。

适用于任何遵循 OpenAI /v1/chat/completions 协议的服务：
  - DeepSeek        api_base_url = https://api.deepseek.com/v1   version = deepseek-chat
  - 硅基流动         api_base_url = https://api.siliconflow.cn/v1 version = Qwen/Qwen2.5-7B-Instruct
  - 本地 vLLM/Ollama api_base_url = http://127.0.0.1:8000/v1      version = 模型名

在 configs/model_config.py 的 ONLINE_LLM_MODEL 中配置：
    "deepseek-api": {
        "api_key": "sk-xxx",
        "api_base_url": "https://api.deepseek.com/v1",
        "version": "deepseek-chat",
        "provider": "OpenAICompatWorker",
    },
"""
import json
import sys
from typing import Iterator, Dict, List, Literal

from fastchat import conversation as conv
from fastchat.conversation import Conversation

from configs import logger, log_verbose
from server.model_workers.base import ApiModelWorker, ApiChatParams
from server.utils import get_httpx_client


DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL_VERSION = "deepseek-chat"


class OpenAICompatWorker(ApiModelWorker):
    def __init__(
            self,
            *,
            model_names: List[str] = ("deepseek-api",),
            controller_addr: str = None,
            worker_addr: str = None,
            version: str = DEFAULT_MODEL_VERSION,
            **kwargs,
    ):
        kwargs.update(model_names=model_names, controller_addr=controller_addr, worker_addr=worker_addr)
        kwargs.setdefault("context_len", 64000)
        super().__init__(**kwargs)
        self.version = version

    def do_chat(self, params: ApiChatParams) -> Iterator[Dict]:
        params.load_config(self.model_names[0])
        if log_verbose:
            logger.info(f"{self.__class__.__name__}: params: {params}")

        base_url = (params.api_base_url or DEFAULT_BASE_URL).rstrip("/")
        url = f"{base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {params.api_key}",
        }
        data = {
            "model": params.version or self.version,
            "messages": params.messages,
            "temperature": params.temperature,
            "stream": True,
        }
        if params.max_tokens:
            data["max_tokens"] = params.max_tokens

        text = ""
        with get_httpx_client() as client:
            with client.stream("POST", url, headers=headers, json=data) as response:
                if response.status_code != 200:
                    body = "".join(response.iter_text())
                    logger.error(f"请求 {url} 失败：{response.status_code} {body[:800]}")
                    raise RuntimeError(f"HTTP {response.status_code}: {body[:300]}")

                for line in response.iter_lines():
                    if not line:
                        continue
                    if line.startswith("data: "):
                        line = line[6:]
                    if line.strip() == "[DONE]":
                        break
                    try:
                        resp = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    choices = resp.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    if chunk := delta.get("content"):
                        text += chunk
                        yield {"error_code": 0, "text": text}

    def make_conv_template(self, conv_template: str = None, model_path: str = None) -> Conversation:
        return conv.Conversation(
            name=self.model_names[0],
            system_message="你是一个乐于助人的AI助手，请用简洁准确的中文回答用户的问题。",
            messages=[],
            roles=["user", "assistant", "system"],
            sep="\n###",
            stop_str="###",
        )


if __name__ == "__main__":
    import uvicorn
    from server.utils import MakeFastAPIOffline
    from fastchat.serve.model_worker import app

    worker = OpenAICompatWorker(
        controller_addr="http://127.0.0.1:20001",
        worker_addr="http://127.0.0.1:20002",
    )
    sys.modules["fastchat.serve.model_worker"].worker = worker
    MakeFastAPIOffline(app)
    uvicorn.run(app, port=20002)