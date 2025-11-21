import asyncio
import time
from collections import deque
from dataclasses import dataclass
from typing import Optional

import litellm
import json
import numpy as np
import yaml
from sentence_transformers import SentenceTransformer

from hirag import HiRAG, QueryParam
from hirag.base import BaseKVStorage
from hirag._utils import compute_args_hash


with open("key_gemini.json", "r", encoding="utf-8") as key_file:
    LIST_GEMINI_KEY = list(json.load(key_file).values())

# ===== Load config =====
with open("config.yaml", "r", encoding="utf-8") as config_file:
    CONFIG = yaml.safe_load(config_file)

# ===== Gemini LLM config =====
GEMINI_MODEL = "gemini/gemini-2.0-flash-001"
if not LIST_GEMINI_KEY:
    raise ValueError("Need at least one Gemini API key.")

_gemini_key_lock = asyncio.Lock()
_current_key_index = 0


async def _get_current_gemini_key() -> str:
    async with _gemini_key_lock:
        return LIST_GEMINI_KEY[_current_key_index]


async def _advance_gemini_key() -> str:
    global _current_key_index
    async with _gemini_key_lock:
        _current_key_index = (_current_key_index + 1) % len(LIST_GEMINI_KEY)
        return LIST_GEMINI_KEY[_current_key_index]


# ===== Local embedding function (SentenceTransformer) =====


@dataclass
class EmbeddingFunc:
    embedding_dim: int
    max_token_size: int
    func: callable

    async def __call__(self, *args, **kwargs) -> np.ndarray:
        return await self.func(*args, **kwargs)


def wrap_embedding_func_with_attrs(**kwargs):
    """Wrap a function with attributes (embedding_dim, max_token_size, ...)"""

    def final_decro(func) -> EmbeddingFunc:
        new_func = EmbeddingFunc(**kwargs, func=func)
        return new_func

    return final_decro


# Khởi tạo model embedding local (có thể đổi sang model khác nếu muốn)
# Loading the model to CPU to avoid OutOfMemoryError on GPU
_embedding_model = SentenceTransformer("AITeamVN/Vietnamese_Embedding", device='cpu')


@wrap_embedding_func_with_attrs(embedding_dim=1024, max_token_size=512)
async def Local_Vietnamese_Embedding(texts: list[str]) -> np.ndarray:
    """
    Hàm embedding dùng model local SentenceTransformer.
    Model: AITeamVN/Vietnamese_Embedding
    """

    # SentenceTransformer.encode() là hàm đồng bộ -> chạy trong thread pool
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.get_event_loop()

    embeddings = await loop.run_in_executor(
        None,
        lambda: _embedding_model.encode(
            texts, convert_to_numpy=True, show_progress_bar=False
        ),
    )
    # Debug print to verify actual embedding dimension
    print(f"DEBUG: Local_Vietnamese_Embedding produced shape: {embeddings.shape}")
    return np.array(embeddings)


# ===== Gemini LLM wrapper (có cache KV giống DeepSeek) =====


_rate_limit_lock = asyncio.Lock()
_call_timestamps: deque[float] = deque()


async def _respect_free_tier_quota(max_calls: int = 10, window_seconds: int = 60):
    """
    Ensure we don't exceed Gemini free-tier rate limit (≈15 req/min per model).
    """
    async with _rate_limit_lock:
        now = time.time()
        # Drop timestamps older than the window
        while _call_timestamps and now - _call_timestamps[0] > window_seconds:
            _call_timestamps.popleft()

        if len(_call_timestamps) >= max_calls:
            sleep_for = window_seconds - (now - _call_timestamps[0]) + 1
            sleep_for = max(1, sleep_for)
            await asyncio.sleep(sleep_for)
            now = time.time()
            while _call_timestamps and now - _call_timestamps[0] > window_seconds:
                _call_timestamps.popleft()

        _call_timestamps.append(time.time())


async def _call_gemini_with_rotation(messages: list[dict], **kwargs) -> str:
    """
    Try up to len(LIST_GEMINI_KEY) keys until one succeeds.
    """
    last_exc: Optional[Exception] = None
    for _ in range(len(LIST_GEMINI_KEY)):
        api_key = await _get_current_gemini_key()
        try:
            response = await litellm.acompletion(
                model=GEMINI_MODEL,
                messages=messages,
                api_key=api_key,
                **kwargs,
            )
            choice = response.choices[0]
            if isinstance(choice.message, dict):
                content = choice.message.get("content", "")
            else:
                content = getattr(choice.message, "content", "")
            if isinstance(content, list):
                content = " ".join(
                    part if isinstance(part, str) else str(part) for part in content
                )
            return content
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
        await _advance_gemini_key()

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("All Gemini API keys failed.")


async def gemini_model_if_cache(
    prompt, system_prompt=None, history_messages: list[dict] = [], **kwargs
) -> str:
    """
    Wrapper cho Gemini LLM, hỗ trợ:
    - system_prompt
    - history_messages (danh sách messages dạng OpenAI-style)
    - hashing_kv để cache kết quả (HiRAG KV storage)
    """

    hashing_kv: BaseKVStorage = kwargs.pop("hashing_kv", None)

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(history_messages or [])
    messages.append({"role": "user", "content": prompt})

    # ----- cache bằng hashing_kv (giống deepseek) -----
    if hashing_kv is not None:
        args_hash = compute_args_hash(GEMINI_MODEL, messages)
        if_cache_return = await hashing_kv.get_by_id(args_hash)
        if if_cache_return is not None:
            return if_cache_return["return"]

    await _respect_free_tier_quota()
    content = await _call_gemini_with_rotation(messages, **kwargs)

    # ----- lưu cache -----
    if hashing_kv is not None:
        await hashing_kv.upsert(
            {args_hash: {"return": content, "model": GEMINI_MODEL}}
        )

    return content


# ===== Khởi tạo HiRAG với Gemini LLM + local embedding =====
_hirag_cfg = CONFIG.get("hirag", {})
HIRAG_WORKING_DIR = _hirag_cfg.get("working_dir", "law_test")
HIRAG_ENABLE_LLM_CACHE = _hirag_cfg.get("enable_llm_cache", False)
HIRAG_ENABLE_HIERACHICAL_MODE = _hirag_cfg.get("enable_hierachical_mode", True)
HIRAG_EMBEDDING_BATCH_NUM = _hirag_cfg.get("embedding_batch_num", 6)
HIRAG_EMBEDDING_FUNC_MAX_ASYNC = _hirag_cfg.get("embedding_func_max_async", 8)
HIRAG_ENABLE_NAIVE_RAG = _hirag_cfg.get("enable_naive_rag", True)

# tạo folder law_test và đảm bảo sạch sẽ nếu đã tồn tại
# import os
# import shutil

# if os.path.exists(HIRAG_WORKING_DIR):
#     shutil.rmtree(HIRAG_WORKING_DIR) # Remove the directory if it exists
# os.makedirs(HIRAG_WORKING_DIR) # Then create it fresh

graph_func = HiRAG(
    working_dir=HIRAG_WORKING_DIR,
    enable_llm_cache=HIRAG_ENABLE_LLM_CACHE,
    embedding_func=Local_Vietnamese_Embedding,
    best_model_func=gemini_model_if_cache,
    cheap_model_func=gemini_model_if_cache,
    enable_hierachical_mode=HIRAG_ENABLE_HIERACHICAL_MODE,
    embedding_batch_num=HIRAG_EMBEDDING_BATCH_NUM,
    embedding_func_max_async=HIRAG_EMBEDDING_FUNC_MAX_ASYNC,
    enable_naive_rag=HIRAG_ENABLE_NAIVE_RAG,
)

# Import nest_asyncio to allow nested event loops in environments like Colab
import nest_asyncio
nest_asyncio.apply()

# Ví dụ cách dùng:
# 1. Index 1 file text (bạn tự sửa đường dẫn cho phù hợp)
# with open("./nghiquyet18.txt", "r", encoding="utf-16") as f:
#     graph_func.insert(f.read())
#
# 2. Thực hiện truy vấn
print("Perform hi search with Gemini + local embedding:")
print("Nhập câu hỏi (gõ 'exit' để thoát):")
while True:
    user_query = input("> ").strip()
    if user_query.lower() == "exit":
        break
    if not user_query:
        continue
    answer = graph_func.query(user_query, param=QueryParam(mode="hi"))
    print(answer)