# Public Health Research Assistant (RAG)

![CI](https://github.com/danielgolmohammadi1/public-health-rag/actions/workflows/ci.yml/badge.svg)

Ask questions about substance use treatment and public health, and get answers grounded in
open-access research documents, with citations to the exact passages used. When the documents
don't cover a question, the assistant says so.

> Work in progress. See [SPEC.md](SPEC.md) for the plan and milestones.

## Setup

Requires Python 3.11.

```bash
git clone https://github.com/danielgolmohammadi1/public-health-rag.git
cd public-health-rag
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your API key(s); .env is gitignored
```

## Data

The corpus is open-access PubMed Central articles (CC0 / CC BY / CC BY-NC only) plus
public-domain CDC MMWR articles and SAMHSA reports. Raw files are gitignored; every document
is listed in [data/sources.csv](data/sources.csv) and can be re-downloaded:

```bash
python -m scripts.download_pmc --limit 5       # quick test run
python -m scripts.download_pmc                 # full PubMed Central download
python -m scripts.download_reports             # CDC + SAMHSA reports from data/report_urls.csv
```

Re-running is safe: files already on disk are skipped.

## Development

```bash
ruff check .   # lint
pytest         # tests
```

Settings live in `config.yaml`. Set `LLM_PROVIDER` in `.env` to switch between
`anthropic`, `openai`, and `ollama` (free, local).
