## Purpose
Short, focused instructions to help an AI coding assistant become productive in this repository (HiRAG).

Keep answers actionable and repository-specific. Prefer editing the small set of files named below when implementing features or fixes.

## Big picture (what this repo does)
- HiRAG implements a Hierarchical RAG (retrieval-augmented generation) pipeline built around:
  - `hirag/HiRAG` (class in `hirag/hirag.py`): the primary orchestrator. It manages storages, embedding and LLM functions, chunking, entity extraction and queries.
  - `hirag/_llm.py`: async wrappers for OpenAI/Azure OpenAI calls (complete + embeddings) with retry logic and optional caching (via hashing_kv).
  - `hirag/_op.py`: text chunking, entity/relation extraction, hierarchical retrieval flows and community report generation.
  - `hirag/_storage/*`: pluggable storage implementations (JSON KV, NanoVectorDB, NetworkX, Neo4j, etc). These provide a common Base* interface in `hirag/base.py`.

## Key integration points and flows
- Insert flow: call `HiRAG.insert` (sync wrapper calls `ainsert`) -> chunking (`get_chunks`) -> upsert to `text_chunks` and vector DB -> entity extraction (`extract_entities` / `extract_hierarchical_entities`) -> graph upsert -> clustering & community report.
- Query flow: call `HiRAG.query` (sync wrapper calls `aquery`) -> chooses one of the retrieval strategies from `_op.py` (naive, hi, hi_bridge, hi_local, hi_global, hi_nobridge) and returns the LLM-backed answer.
- LLM calls: `hirag/_llm.py` exposes functions like `gpt_4o_complete`, `gpt_35_turbo_complete`, and `openai_embedding`. These functions use tenacity retries and support an optional `hashing_kv` for response caching (hash computed with `compute_args_hash` in `hirag/_utils.py`).
- Namespacing & IDs: documents and chunks use hashed ids with `compute_mdhash_id` (prefixes like `doc-`, `chunk-`). Storage namespace may depend on `working_dir` (used when building Neo4j labels).

## Project-specific conventions (important to follow)
- Synchronous convenience methods exist (e.g., `HiRAG.insert`, `HiRAG.query`) but the core is async — use `always_get_an_event_loop()` in `hirag/_utils.py` if you need to call async APIs from sync code.
- Embedding functions are wrapped by `wrap_embedding_func_with_attrs` and decorated with `limit_async_func_call` — preserve that pattern when adding new embedding backends.
- LLM prompt templates live in `hirag/prompt.py`. Outputs often use delimiter-based formats and must follow exact templates (e.g., tuple_delimiter/record_delimiter/GRAPH_FIELD_SEP). When editing prompt text, preserve the template tokens.
- Caching: LLMs are cached via `llm_response_cache` and `compute_args_hash`. If you change LLM call shapes, update the hash inputs accordingly to avoid cache poisoning.
- Storage contracts: implement `BaseKVStorage`, `BaseVectorStorage`, `BaseGraphStorage` contracts in `hirag/base.py`. When adding or changing a storage driver, follow existing methods: `index_start_callback`, `index_done_callback`, `upsert`, `get_node`, `upsert_node`, `upsert_edge`, `clustering`, etc.

## Developer workflows (how to run & debug)
- Setup: Python >= 3.9. Install dependencies from `requirements.txt` (pip install -r requirements.txt). `setup.py` packages the project.
- Quick smoke: edit `config.yaml` with API keys and endpoints (OpenAI/GLM/Azure settings), then run a sample script like `python hi_Search_openai.py`. That script shows common patterns: it loads `config.yaml`, creates a `HiRAG` instance and calls `insert`/`query`.
- Tests & evaluation: check `eval/` for evaluation harnesses (e.g., `eval/test_openai.py`, `eval/test_deepseek.py`) and `eval/batch_eval.py` for batch operations. Use those to reproduce published evaluation runs.
- Debugging tips:
  - Logs: `hirag/_utils.py` defines `logger` — enable DEBUG to trace insertion and retrieval pipelines.
  - LLM retries: LLM calls use tenacity — transient network issues will be retried. To reproduce an API error, set bad keys in `config.yaml` and inspect traces in `_llm.py`.
  - Event loop issues: if you hit `RuntimeError: There is no current event loop`, use `always_get_an_event_loop()` as other code does.

## Examples to reference in-code
- Use `hi_Search_openai.py` as the canonical runnable example: it reads `config.yaml`, constructs `HiRAG(...)`, inserts a text file and runs `query`.
- Prompts: `hirag/prompt.py` contains `PROMPTS['hi_entity_extraction']` and `PROMPTS['community_report']` — follow these exact formats when building LLM prompt outputs.
- Storage: `hirag/_storage/gdb_neo4j.py` shows how namespace/labels are constructed and how graph clustering uses Neo4j GDS Leiden. If you change clustering behavior, update both `hirag/hirag.py` defaults and `gdb_neo4j.py`.

## What to change vs. what not to change
- Safe edits: small fixes in prompt templates, bug fixes in `_utils.py`, adding unit tests under `eval/` or new storage adapters following existing Base* interfaces.
- Risky edits: changing the shapes of LLM call signatures, changing id/hash schemes, or altering prompt-delimiters without coordinated updates to extraction/parsing code (e.g., `_op.py` extraction expects strict formats).

## Minimal checklist for PRs
1. Run a quick smoke: `python hi_Search_openai.py` with a minimal `config.yaml` (redact keys in PR demo). Verify insert + query produce no exceptions.
2. If changing LLM or embedding behavior, ensure caching behavior is accounted for (`compute_args_hash` and `llm_response_cache`).
3. If adding storage, implement and test `index_start_callback` and `index_done_callback` and ensure `namespace` generation matches existing expectations.
4. Update `requirements.txt` if you add runtime deps.

## Where to look next (useful files)
- Core: `hirag/hirag.py`, `hirag/_llm.py`, `hirag/_op.py`, `hirag/_utils.py`, `hirag/prompt.py`
- Storages: `hirag/_storage/*.py` (e.g., `gdb_neo4j.py`, `kv_json.py`, `vdb_nanovectordb.py`)
- Examples & eval: `hi_Search_openai.py`, `hi_Search_deepseek.py`, `eval/` folder
- Config: `config.yaml` (runtime API keys & model choices)

## If anything is unclear
- Tell me which part you want expanded (deployment, adding a storage, adapting prompts, or running the eval suite). I'll iterate the instructions.
