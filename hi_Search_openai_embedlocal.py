import asyncio
import os
import logging
import numpy as np
import yaml
from hirag import HiRAG, QueryParam
from openai import AsyncOpenAI, RateLimitError, APIConnectionError
from sentence_transformers import SentenceTransformer
from dataclasses import dataclass
from hirag.base import BaseKVStorage
from hirag._utils import compute_args_hash
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

# Load configuration from YAML file
with open('config.yaml', 'r') as file:
    config = yaml.safe_load(file)

# Extract configurations
OPENAI_MODEL = config['openai']['model']
OPENAI_API_KEY = config['openai']['api_key']
OPENAI_URL = config['openai']['base_url']

HF_CONFIG = config.get('huggingface', {})
LOCAL_EMBEDDING_MODEL = HF_CONFIG.get('embedding_model', "AITeamVN/Vietnamese_Embedding")
LOCAL_EMBEDDING_DIM = HF_CONFIG.get('embedding_dim', 1024)
LOCAL_EMBEDDING_DEVICE = HF_CONFIG.get('device', 'cpu')
LOCAL_EMBEDDING_BATCH_SIZE = HF_CONFIG.get('batch_size', 32)
LOCAL_NORMALIZE = HF_CONFIG.get('normalize_embeddings', True)

@dataclass
class EmbeddingFunc:
    embedding_dim: int
    max_token_size: int
    func: callable

    async def __call__(self, *args, **kwargs) -> np.ndarray:
        return await self.func(*args, **kwargs)

def wrap_embedding_func_with_attrs(**kwargs):
    """Wrap a function with attributes"""

    def final_decro(func) -> EmbeddingFunc:
        new_func = EmbeddingFunc(**kwargs, func=func)
        return new_func

    return final_decro

_local_embedding_model = SentenceTransformer(
    LOCAL_EMBEDDING_MODEL,
    device=LOCAL_EMBEDDING_DEVICE,
)


@wrap_embedding_func_with_attrs(
    embedding_dim=LOCAL_EMBEDDING_DIM,
    max_token_size=config['model_params']['max_token_size'],
)
async def Local_Vietnamese_Embedding(texts: list[str]) -> np.ndarray:
    """Embedding bằng model local AITeamVN/Vietnamese_Embedding."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

    embeddings = await loop.run_in_executor(
        None,
        lambda: _local_embedding_model.encode(
            texts,
            batch_size=LOCAL_EMBEDDING_BATCH_SIZE,
            convert_to_numpy=True,
            show_progress_bar=False,
            normalize_embeddings=LOCAL_NORMALIZE,
        ),
    )
    return np.array(embeddings)

@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=4, max=10),
    retry=retry_if_exception_type((RateLimitError, APIConnectionError)),
)
async def OPENAI_model_if_cache(
    prompt, system_prompt=None, history_messages=[], **kwargs
) -> str:
    openai_async_client = AsyncOpenAI(
        api_key=OPENAI_API_KEY, base_url=OPENAI_URL
    )
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    # Get the cached response if having-------------------
    hashing_kv: BaseKVStorage = kwargs.pop("hashing_kv", None)
    messages.extend(history_messages)
    messages.append({"role": "user", "content": prompt})
    if hashing_kv is not None:
        args_hash = compute_args_hash(OPENAI_MODEL, messages)
        if_cache_return = await hashing_kv.get_by_id(args_hash)
        if if_cache_return is not None:
            return if_cache_return["return"]
    # -----------------------------------------------------

    response = await openai_async_client.chat.completions.create(
        model=OPENAI_MODEL, messages=messages, **kwargs
    )

    # Cache the response if having-------------------
    if hashing_kv is not None:
        await hashing_kv.upsert(
            {args_hash: {"return": response.choices[0].message.content, "model": OPENAI_MODEL}}
        )
    # -----------------------------------------------------
    return response.choices[0].message.content


graph_func = HiRAG(working_dir=config['hirag']['working_dir'],
                      enable_llm_cache=config['hirag']['enable_llm_cache'],
                      embedding_func=Local_Vietnamese_Embedding,
                      best_model_func=OPENAI_model_if_cache,
                      cheap_model_func=OPENAI_model_if_cache,
                      enable_hierachical_mode=config['hirag']['enable_hierachical_mode'], 
                      embedding_batch_num=config['hirag']['embedding_batch_num'],
                      embedding_func_max_async=config['hirag']['embedding_func_max_async'],
                      enable_naive_rag=config['hirag']['enable_naive_rag'])

# comment this if the working directory has already been indexed
# with open("./nghiquyet18.txt", "r", encoding="utf-16") as f:
#     graph_func.insert(f.read())


# print("Perform hi search:")
# print(graph_func.query("What are the top themes in this story?", param=QueryParam(mode="hi")))


print("Perform hi search with OpenAI:")
print("Nhập câu hỏi (gõ 'exit' để thoát):")
while True:
    user_query = input("> ").strip()
    if user_query.lower() == "exit":
        break
    if not user_query:
        continue
    answer = graph_func.query(user_query, param=QueryParam(mode="hi"))
    print(answer)