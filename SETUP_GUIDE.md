# Local Setup & Reproducible Startup Guide — MissDesk

## Prerequisites
- macOS (Apple Silicon recommended, 16 GB RAM tested) or Linux with Python 3.11+
- Local `llama-server` (included with Homebrew Ollama on macOS) and cached `llama3.2:3b` GGUF model
- Internet access once to download public University of St. Thomas policy PDFs and the 133 MB `BAAI/bge-small-en-v1.5` embedding model (runs fully offline thereafter)

## 1. Install Dependencies
```bash
git clone https://github.com/ChanduEsukula/MissDesk.git
cd MissDesk
git checkout feat/grounded-admissions-agent
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

## 2. Download Official UST Policies & Build the Local Hybrid RAG Index
Official university handbooks are not committed to Git; run the reproducible ingestion and indexing scripts locally:
```bash
python3 ingest_policies.py
python3 rag.py
```
This downloads permitted public sources into `data/policies/`, writes `source_manifest.json` and `SOURCE_INVENTORY.md`, and builds the persistent FAISS + SQLite FTS5 index in `data/rag_index/`.

## 3. Start MissDesk Locally
```bash
bash run.sh
```
Open **http://127.0.0.1:8765** in your browser.
- `llama-server` listens on `http://127.0.0.1:11440` (`llama3.2:3b`, `-ngl 99 -c 4096`).
- FastAPI (`uvicorn`) listens on `http://127.0.0.1:8765`.

## 4. Run Tests & Evaluations
```bash
source .venv/bin/activate
pytest -v                 # 14 fast unit/integration/RAG/PDF/security tests
python3 check.py          # Legacy scheduling regression test (live Llama)
python3 eval_runner.py    # Full 32-case live evaluation + RAG ablation study
```

## 5. Optional: Live Google Calendar & Gmail OAuth Mode
MissDesk defaults to `MISSDESK_MODE=test` so no external emails or calendar events are ever modified accidentally. To connect a personal demo Google account, see [GOOGLE_OAUTH_SETUP.md](GOOGLE_OAUTH_SETUP.md).
