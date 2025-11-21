## HiRAG + Gemini (LiteLLM) Quickstart

This guide assumes macOS with Python 3.10 installed. Replace paths/keys as needed.

### 1. Create and activate a Conda env

```bash
conda create -n hirag python=3.10 -y
conda activate hirag
```

If you prefer `python -m venv`, create the environment, then `source venv/bin/activate`.

### 2. Install dependencies

From the repo root (`... /HiRAG`):

```bash
pip install -r requirements.txt
```

### 3. Configure API keys

1. Copy the template and create your key file:
   ```bash
   cp key_gemini_example.json key_gemini.json
   ```
2. Visit Google AI Studio, create Gemini API keys, and paste them into `key_gemini.json` values. The script reads this file automatically.

### 4. Update runtime config

Edit `config.yaml` to set the `hirag` section (working dir, cache flags, etc.). The Gemini LiteLLM script reads these values just like the GLM example.

### 5. (First run only) index your corpus

Open `hi_Search_gemini_LiteLLM.py` and ensure the block around lines 229‑232 is **uncommented** to insert a source file, e.g.:

```python
with open("./nghiquyet18.txt", "r", encoding="utf-16") as f:
    graph_func.insert(f.read())
```

Run the script once to build `law_test/` (or your configured working dir). After indexing completes, comment the block again so subsequent runs skip re-indexing.

### 6. Run the interactive RAG demo

```bash
python hi_Search_gemini_LiteLLM.py
```

The script loads the cached storages, then prompts:

```
Perform hi search with Gemini + local embedding:
Nhập câu hỏi (gõ 'exit' để thoát):
```

Type Vietnamese questions; enter `exit` to quit. Responses are generated via Gemini through LiteLLM and always use the hierarchical retrieval pipeline.

### Troubleshooting

- Missing modules (`litellm`, `sentence_transformers`, etc.) → ensure the Conda env is active and reinstall requirements.
- Changing working dir or config → edit `config.yaml` and delete the old cache folder if you need a clean rebuild.
- New documents → uncomment the insert block again, point to the new file, run once, then re-comment.

