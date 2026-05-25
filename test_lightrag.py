import asyncio
import os, sys, pickle
from dotenv import load_dotenv
load_dotenv()
os.environ["MINERU_MODEL_SOURCE"] = "modelscope"
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

from functools import partial

from raganything import RAGAnything, RAGAnythingConfig
from lightrag.llm.openai import openai_complete_if_cache, openai_embed
from lightrag.utils import EmbeddingFunc

CACHE_FILE = "./output/parsed_content.pkl"


async def do_parse():
    """第一步：解析 PDF（不需要 vLLM，GPU 全给 MinerU）"""
    config = RAGAnythingConfig(
        working_dir="./rag_storage",
        parser="mineru",
        parse_method="auto",
    )
    rag = RAGAnything(config=config)
    content_list, doc_id = await rag.parse_document(
        file_path="/home/myh/myh_study/agent/AIDAR/test.pdf",
        output_dir="./output",
        parse_method="auto",
    )
    with open(CACHE_FILE, "wb") as f:
        pickle.dump({"content_list": content_list, "doc_id": doc_id}, f)
    print(f"解析完成: {len(content_list)} 个内容块, doc_id={doc_id}")
    print(f"已缓存到 {CACHE_FILE}")


async def do_insert():
    """第二步：启动 vLLM 后运行，embedding 入库"""
    api_key = os.getenv("DOUBAO_API_KEY")
    base_url = "https://ark.cn-beijing.volces.com/api/coding/v3"

    with open(CACHE_FILE, "rb") as f:
        data = pickle.load(f)
    content_list = data["content_list"]
    doc_id = data["doc_id"]
    print(f"加载缓存: {len(content_list)} 个内容块")

    config = RAGAnythingConfig(
        working_dir="./rag_storage",
        parser="mineru",
        parse_method="auto",
        enable_image_processing=True,
        enable_table_processing=True,
        enable_equation_processing=True,
    )

    def llm_model_func(prompt, system_prompt=None, history_messages=[], **kwargs):
        return openai_complete_if_cache(
            "Doubao-Seed-2.0-lite", prompt,
            system_prompt=system_prompt, history_messages=history_messages,
            api_key=api_key, base_url=base_url, **kwargs,
        )

    def vision_model_func(prompt, system_prompt=None, history_messages=[], image_data=None, messages=None, **kwargs):
        if messages:
            return openai_complete_if_cache(
                "Doubao-Seed-2.0-lite", "",
                system_prompt=None, history_messages=[], messages=messages,
                api_key=api_key, base_url=base_url, **kwargs,
            )
        elif image_data:
            return openai_complete_if_cache(
                "Doubao-Seed-2.0-lite", "",
                system_prompt=None, history_messages=[],
                messages=[
                    {"role": "system", "content": system_prompt} if system_prompt else None,
                    {"role": "user", "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}},
                    ]},
                ],
                api_key=api_key, base_url=base_url, **kwargs,
            )
        else:
            return llm_model_func(prompt, system_prompt, history_messages, **kwargs)

    embedding_func = EmbeddingFunc(
        embedding_dim=1024,
        max_token_size=8192,
        func=partial(
            openai_embed.func,
            model="/home/myh/.cache/modelscope/hub/models/Qwen/Qwen3-Embedding-0___6B",
            api_key="vllm",
            base_url="http://localhost:8000/v1",
        ),
    )

    rag = RAGAnything(
        config=config,
        llm_model_func=llm_model_func,
        vision_model_func=vision_model_func,
        embedding_func=embedding_func,
        lightrag_kwargs={
            "max_parallel_insert": 8,
            "llm_model_max_async": 16,
            "embedding_func_max_async": 32,
            "embedding_batch_num": 64,
            "kv_storage": "PGKVStorage",
            "vector_storage": "PGVectorStorage",
            "graph_storage": "NetworkXStorage",
            "doc_status_storage": "PGDocStatusStorage",
            "workspace": "default",
        },
    )

    await rag.insert_content_list(content_list, file_path="/home/myh/myh_study/agent/AIDAR/test.pdf", doc_id=doc_id)
    print("入库完成")

    text_result = await rag.aquery("What are the main findings shown in the figures and tables?", mode="hybrid")
    print("查询结果:", text_result)


async def main():
    if len(sys.argv) < 2:
        print("用法: python test_lightrag.py parse  (解析，不需vLLM)")
        print("      python test_lightrag.py insert (入库，需先启动vLLM)")
        return
    cmd = sys.argv[1]
    if cmd == "parse":
        await do_parse()
    elif cmd == "insert":
        await do_insert()


if __name__ == "__main__":
    asyncio.run(main())
