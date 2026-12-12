# -*- coding: utf-8 -*-
"""本地检索自检：验证建好的知识库能正确召回

用法（TraceRAG 根目录）：
    python scripts/check_retrieval.py --kb wiki_c250 --query "什么是计算化学"
"""
import argparse
import asyncio
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

os.environ.setdefault("BGE_MODEL_PATH", r"D:\ai-models\bge-large-zh-v1.5")
os.environ.setdefault("NLTK_DATA", r"D:\fufan-run\nltk_data")

from configs import EMBEDDING_MODEL, DEFAULT_VS_TYPE


async def run(kb_name: str, queries: list, top_k: int) -> None:
    from server.knowledge_base.kb_service.base import KBServiceFactory

    kb = await KBServiceFactory.get_service_by_name(kb_name)
    if kb is None:
        print("[失败] 知识库在 MySQL 中不存在:", kb_name)
        return
    print("知识库: %s  向量库: %s  模型: %s"
          % (kb_name, getattr(kb, "vs_path", "?"), kb.embed_model))

    # 注意：kb.list_docs() 内部对 async 的 list_docs_from_db 没有 await，会抛
    # TypeError，这里直接读向量库的 docstore 统计
    vs = await kb.load_vector_store()
    with vs.acquire() as store:
        print("片段总数: %d" % len(store.docstore._dict))

    for query in queries:
        print("\n--- 查询: %s (top_k=%d) ---" % (query, top_k))
        hits = await kb.search_docs(query, top_k=top_k)
        if not hits:
            print("  未召回任何片段")
            continue
        for i, (doc, score) in enumerate(hits, 1):
            preview = doc.page_content.replace("\n", " ")[:160]
            print("  [%d] score=%.4f  %s" % (i, score, preview))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kb", default="wiki_c250")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--query", action="append", default=None)
    parser.add_argument("--from-file", default=None,
                        help="从 jsonl 前 N 条生成查询（按 title）")
    args = parser.parse_args()

    if args.query:
        queries = args.query
    elif args.from_file:
        import json
        queries = []
        with open(args.from_file, encoding="utf-8") as fh:
            for line in fh:
                obj = json.loads(line)
                title = (obj.get("title") or "").strip('"')
                if title and title not in queries:
                    queries.append(title)
                if len(queries) >= 5:
                    break
    else:
        queries = ["什么是计算化学", "机器学习是什么"]

    asyncio.run(run(args.kb, queries, args.top_k))
    return 0


if __name__ == "__main__":
    sys.exit(main())
