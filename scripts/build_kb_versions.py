# -*- coding: utf-8 -*-
"""按不同 chunk_size 建立多个知识库版本（index_version）

用途：AI 质量评测平台做「chunk_size 参数对比」实验时需要多个可独立检索的索引。
每个版本是一个独立知识库：wiki_c{chunk_size}，同一份源数据、同一 embedding 模型，
只有切分粒度不同。

为什么要绕开项目的 create_kb / add_doc：
- base.py 里 create_kb() 调 add_kb_to_db(...) 但没 await，且实参个数与函数签名不符
  （签名要 session, kb_name, ..., user_id 六参），调用从来不会真正写库；
  这正是服务器 knowledge_base 表长期为 0 条、知识库问答返回 404 的根因。
- save_vector_store() 里 self.load_vector_store().save(...) 对 coroutine 调 .save，
  会 AttributeError。
因此本脚本：自己切分 → 调 do_add_doc（抛开了 add_doc 的入库耦合）→ 显式 await
load_vector_store() 后 save，并用 mysql 客户端补写库记录。

用法（在 TraceRAG 根目录运行）：
    python scripts/build_kb_versions.py --sizes 250 500 --limit 1500
"""
import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# 必须在 import configs 之前设置
os.environ.setdefault("BGE_MODEL_PATH", r"D:\ai-models\bge-large-zh-v1.5")
os.environ.setdefault("NLTK_DATA", r"D:\fufan-run\nltk_data")

from configs import EMBEDDING_MODEL, DEFAULT_VS_TYPE, KB_ROOT_PATH

MYSQL_EXE = r"D:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
MYSQL_ARGS = ["-h", "127.0.0.1", "-P", "3307", "-u", "root"]
DEFAULT_USER_ID = "01ef9eea-bfa5-4743-996e-fe455b3cf7de"  # 本地 demo 账号


def load_jsonl(path: str, limit: int = 0) -> list:
    """读取 jsonl 为 [(id, title, contents)]；limit=0 表示全量"""
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            text = (obj.get("contents") or "").strip()
            if not text:
                continue
            rows.append({
                "id": obj.get("id"),
                "title": (obj.get("title") or "").strip('"'),
                "contents": text,
            })
            if limit and len(rows) >= limit:
                break
    return rows


def mysql_exec(sql: str) -> str:
    result = subprocess.run(
        [MYSQL_EXE, *MYSQL_ARGS, "-e", sql],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError("MySQL 执行失败: %s\n%s" % (sql[:120], result.stderr))
    return result.stdout


def upsert_kb_record(kb_name: str, vs_type: str, embed_model: str,
                     user_id: str, file_count: int = 0) -> None:
    """补写 knowledge_base 记录（项目的 create_kb 因 bug 从不写库）"""
    mysql_exec(
        "INSERT INTO fufanapi.knowledge_base "
        "(kb_name, kb_info, vs_type, embed_model, file_count, create_time, user_id) "
        "VALUES ('%s', '%s', '%s', '%s', %d, NOW(), '%s');"
        % (kb_name, "%s 评测索引" % kb_name, vs_type, embed_model,
           file_count, user_id))


def clear_kb_record(kb_name: str) -> None:
    mysql_exec("DELETE FROM fufanapi.knowledge_base WHERE kb_name='%s';" % kb_name)
    mysql_exec("DELETE FROM fufanapi.knowledge_file WHERE kb_name='%s';" % kb_name)


def upsert_file_record(kb_name: str, file_name: str, docs_count: int,
                       file_size: int) -> None:
    ext = os.path.splitext(file_name)[-1].lower()
    clear_sql = ("DELETE FROM fufanapi.knowledge_file "
                 "WHERE kb_name='%s' AND file_name='%s';" % (kb_name, file_name))
    mysql_exec(clear_sql)
    mysql_exec(
        "INSERT INTO fufanapi.knowledge_file "
        "(file_name, file_ext, kb_name, document_loader_name, text_splitter_name, "
        " file_version, file_mtime, file_size, custom_docs, docs_count, create_time) "
        "VALUES ('%s', '%s', '%s', 'JSONLoader', 'ChineseRecursiveTextSplitter', "
        " 1, %.1f, %d, 1, %d, NOW());"
        % (file_name, ext, kb_name, os.path.getmtime(_current_source),
           file_size, docs_count))


_current_source = ""


def build_one(kb_name: str, rows: list, filename: str, chunk_size: int,
              chunk_overlap: int, user_id: str) -> dict:
    from langchain.docstore.document import Document
    from server.knowledge_base.kb_service.base import KBServiceFactory

    docs = [Document(page_content=r["contents"],
                     metadata={"source": filename, "title": r["title"]})
            for r in rows]

    kb = KBServiceFactory.get_service(kb_name, DEFAULT_VS_TYPE,
                                      embed_model=EMBEDDING_MODEL)
    os.makedirs(kb.vs_path, exist_ok=True)
    os.makedirs(os.path.join(KB_ROOT_PATH, kb_name, "content"), exist_ok=True)

    # 切分：中文优先的递归切分（分隔符按语义强弱降序）
    from langchain.text_splitter import RecursiveCharacterTextSplitter
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
        keep_separator=True,
    )
    chunks = splitter.split_documents(docs)
    for chunk in chunks:
        chunk.metadata.setdefault("source", filename)
    print("[%s] 切分完成：%d 条原始记录 → %d 个片段（chunk_size=%d, overlap=%d）"
          % (kb_name, len(docs), len(chunks), chunk_size, chunk_overlap), flush=True)

    # 清旧向量库（直接删目录，避开 do_clear_vs 的池缓存问题）
    vs_dir = kb.vs_path
    if os.path.isdir(vs_dir):
        shutil.rmtree(vs_dir, ignore_errors=True)
        os.makedirs(vs_dir, exist_ok=True)

    async def _run():
        from server.knowledge_base.kb_cache.faiss_cache import kb_faiss_pool
        # 丢掉可能残留的内存池句柄，强制从空索引重建
        try:
            kb_faiss_pool.pop((kb.kb_name, kb.vector_name))
        except Exception:
            pass
        await kb.do_add_doc(chunks)
        vs = await kb.load_vector_store()
        vs.save(kb.vs_path)

    print("[%s] 开始向量化（CPU，耗时随片段数增长）..." % kb_name, flush=True)
    asyncio.run(_run())

    index_files = os.listdir(kb.vs_path) if os.path.isdir(kb.vs_path) else []
    if "index.faiss" not in index_files:
        raise RuntimeError("[%s] 向量库未落盘，目录内容: %s"
                           % (kb_name, index_files))

    # 补写 MySQL 记录，让 KBServiceFactory.get_service_by_name 能找到
    clear_kb_record(kb_name)
    upsert_kb_record(kb_name, DEFAULT_VS_TYPE, EMBEDDING_MODEL, user_id,
                     file_count=1)
    upsert_file_record(kb_name, filename, len(chunks), os.path.getsize(_current_source))

    total_chars = sum(len(c.page_content) for c in chunks)
    print("[%s] 完成：%d 片段，平均 %.1f 字，索引文件 %s"
          % (kb_name, len(chunks), total_chars / max(1, len(chunks)),
             ",".join(index_files)), flush=True)
    return {
        "kb_name": kb_name,
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "source_rows": len(docs),
        "chunks": len(chunks),
        "avg_chars": round(total_chars / max(1, len(chunks)), 1),
        "embed_model": EMBEDDING_MODEL,
    }


def main() -> int:
    global _current_source
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", nargs="+", type=int, default=[250, 500])
    parser.add_argument("--overlap", type=int, default=None)
    parser.add_argument("--source",
                        default="knowledge_base/wiki/content/education.jsonl")
    parser.add_argument("--prefix", default="wiki")
    parser.add_argument("--limit", type=int, default=1500,
                        help="只用前 N 条原始记录，0 = 全量")
    parser.add_argument("--user-id", default=DEFAULT_USER_ID)
    args = parser.parse_args()

    src = args.source if os.path.isabs(args.source) else os.path.join(ROOT, args.source)
    if not os.path.isfile(src):
        raise SystemExit("源文件不存在: %s" % src)
    _current_source = src

    rows = load_jsonl(src, args.limit)
    print("载入 %d 条原始记录（源文件 %s）"
          % (len(rows), os.path.basename(src)), flush=True)

    filename = os.path.basename(src)
    summary = []
    for size in args.sizes:
        overlap = args.overlap if args.overlap is not None else max(10, size // 5)
        kb_name = "%s_c%d" % (args.prefix, size)
        summary.append(build_one(kb_name, rows, filename, size, overlap,
                                 args.user_id))

    print("\n===== 建库汇总 =====")
    print("%-14s %-10s %-8s %-12s %s"
          % ("知识库", "chunk_size", "片段数", "平均字数", "embedding"))
    for row in summary:
        print("%(kb_name)-14s %(chunk_size)-10d %(chunks)-8d %(avg_chars)-12s "
              "%(embed_model)s" % row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
