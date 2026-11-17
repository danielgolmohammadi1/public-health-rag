# SPEC: Public Health Research Assistant (RAG)

## How to work with me (read first)
- I'm a CS sophomore building this to learn and to show on my resume. I need to be able to explain every file in an interview.
- Build in the milestones below, one at a time. After each milestone: run the tests, summarize what you built in plain English, and suggest a short commit message. I will run the commit myself.
- Before writing code for a milestone, explain the plan in a few bullets and wait for my OK.
- For the core retrieval function (`retrieve()` in `rag/retriever.py`), write the function signature, docstring and tests first, and let me try implementing it before you do. Then review my version.
- Never hardcode API keys. Use a `.env` file (gitignored) and commit a `.env.example` with placeholder names.
- Keep costs near zero by default: free local embeddings, and an LLM provider I can switch in config.

## Goal
A web app where a user asks a question about substance use treatment and public health, and gets an answer grounded in real research documents, with citations to the exact passages used. It should be able to say "I don't know" when the documents don't cover the question.

Why this project: it extends my prior research on substance use treatment outcomes (TEDS-D data, neural networks, causal inference), and it shows the skills a RAG/LLM research lab looks for: embeddings, a vector database, an orchestration framework, and evaluation.

## Tech stack
- Python 3.11, virtual environment, `requirements.txt` with pinned versions
- LlamaIndex for ingestion, chunking and querying
- ChromaDB (local, persistent) as the vector store
- Embeddings: `sentence-transformers` (start with `BAAI/bge-small-en-v1.5` or `all-MiniLM-L6-v2`, runs on CPU)
- LLM: configurable via `config.yaml` / env var. Support Anthropic API, OpenAI API, and Ollama (free, local) behind one small interface.
- UI: Streamlit
- Testing: pytest. Linting: ruff. CI: GitHub Actions running ruff + pytest on every push.
- Evaluation: RAGAS (faithfulness, answer relevancy, context precision)

## Data
- Target 50 to 150 documents.
- Sources (open access only; check each source's terms before downloading):
  - PubMed Central Open Access subset, via NCBI E-utilities API (search terms like "substance use disorder treatment completion", "opioid treatment retention", "medication for opioid use disorder outcomes")
  - SAMHSA public reports (TEDS annual reports, treatment guidance PDFs)
  - CDC MMWR articles on overdose and treatment
- Store raw files in `data/raw/` (gitignored if large) and a `data/sources.csv` manifest with title, URL, source, date, license note. Commit the manifest, plus a script that re-downloads everything.

## Architecture
```
data/raw  ->  ingest.py (load, clean, chunk, embed)  ->  Chroma (data/index)
                                                            |
user question -> retriever (top-k + optional rerank) -> prompt builder -> LLM -> answer + citations
                                                            |
                                              Streamlit UI shows answer + cited passages
```

## Repo structure
```
public-health-rag/
  README.md
  SPEC.md
  requirements.txt
  config.yaml
  .env.example
  .gitignore
  scripts/
    download_pmc.py
    download_reports.py
  rag/
    __init__.py
    config.py
    loaders.py        # PDF + XML/HTML loading and cleaning
    chunking.py
    index.py          # build/load Chroma index
    retriever.py      # retrieve(query, k) -> list[Chunk]
    llm.py            # provider-agnostic LLM wrapper
    prompts.py
    answer.py         # answer(query) -> Answer(text, citations)
  app/
    streamlit_app.py
  eval/
    questions.jsonl   # 30-50 hand-written Q/A pairs with source doc IDs
    run_eval.py
    results/
  tests/
    test_chunking.py
    test_retriever.py
    test_answer.py
  .github/workflows/ci.yml
```

## Milestones
1. **Setup**: repo skeleton, venv, requirements, ruff, pytest, CI workflow, `.env.example`, README stub. Done when CI is green on an empty test.
2. **Data**: download scripts + `sources.csv`. Done when 50+ documents are in `data/raw/` and the manifest is complete.
3. **Ingest + index**: load, clean (strip references sections, headers/footers), chunk (start at ~512 tokens, 50 overlap), embed, persist to Chroma. Store metadata per chunk: doc_id, title, source, page/section. Done when `python -m rag.index --rebuild` works and tests cover chunking.
4. **Retrieval**: `retrieve(query, k=5)` returning chunks with scores and metadata. I implement this one first (see rules above). Done when tests pass on a tiny fixture index.
5. **Answering with citations**: prompt that forces answers to use only retrieved context, cite as [1], [2], and say "The documents I have don't cover this" when context is insufficient. Done when 5 manual test questions give grounded, cited answers and 2 off-topic questions get refusals.
6. **UI**: Streamlit app with question box, answer, expandable cited passages with source links, and a sidebar showing which LLM and embedding model are active.
7. **Evaluation**: write 30-50 questions in `eval/questions.jsonl` (I'll help write them from the documents). Run RAGAS plus a simple retrieval hit-rate (did the correct doc appear in top-k?). Save a results table to `eval/results/` and paste it into the README.
8. **Polish + deploy**: README with demo GIF, architecture diagram, setup steps, results table, limitations section. Deploy to Streamlit Community Cloud (use a small prebuilt index or a hosted LLM API with my key in Streamlit secrets).

## Stretch goals (only after milestone 8)
- Hybrid search (BM25 + vector) and a cross-encoder reranker, with before/after eval numbers
- Query rewriting for vague questions
- FastAPI backend so the UI and API are separate

## Definition of done
- App runs locally with one command and is deployed with a public link
- CI green, tests cover chunking, retrieval and the refusal behavior
- README has a results table with real numbers from `eval/`
- No secrets in git history

## Resume bullet I'm aiming for (fill numbers in only after they're real)
"Built a RAG research assistant over [N] public health documents using LlamaIndex, ChromaDB and [LLM]; evaluated with RAGAS ([X] faithfulness, [Y]% retrieval hit rate) and deployed with Streamlit."
