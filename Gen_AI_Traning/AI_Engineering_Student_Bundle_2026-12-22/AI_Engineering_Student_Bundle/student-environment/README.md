# The issued environment

One `pyproject.toml` and one lockfile for the whole cohort, so every machine runs
the same versions. The participant guide quotes no version numbers anywhere and
points at this lockfile instead, so if the two disagree, the lockfile wins.

Reissued 25 November 2026. The Claude packages and the local embedding package
were added, and no version already in the lockfile moved.

## Using it in your own repository

Copy these files into the root of your own repository, unchanged:

    pyproject.toml   uv.lock   .python-version
    verify_environment.py   check_models.py   .env.example

Then, from the root of your repository:

    uv sync --locked
    uv run python verify_environment.py

`--locked` stops with an error rather than quietly changing the lockfile. Don't
use `uv add` or `pip install`: both change what you have, and then your results
stop being comparable with everyone else's. If you need a package that isn't
here, ask in the channel.

If you copied an earlier lockfile into your repository, copy these files again,
replacing the old ones, and run `uv sync --locked`.

Appendix A, which is optional, needs one extra package: `uv sync --locked --extra appendix`.

## Verify the install

    uv run python verify_environment.py

40 checks. The first makes sure the verifier is running in the course
environment, and asks uv whether that environment has every package in `uv.lock`
at its locked version. Those are the two causes of `No module named ...`: running
with plain `python` or an editor's Run button instead of `uv run`, and an install
that didn't finish. The rest check each pinned version and the specific API the
course calls in it. No check calls a model or needs a key. The first run after
installing can take a couple of minutes before it prints anything.

If anything fails, do what the FAIL line says: usually run it with `uv run`, or run
`uv sync --locked` from the folder that holds `uv.lock`, then run the verifier again.
If it still fails, post every FAIL line in the channel.

## Set up your key, then check it

You use your own API key: an OpenAI key from your own account at platform.openai.com.
This cohort learns with OpenAI models; a Claude key from the Claude Console also works,
but isn't supported. There is no course gateway.

1. Copy `.env.example` to `.env` at the root of your repository.
2. Set `LLM_PROVIDER`, `LLM_MODEL`, and the key for your provider.
3. Run:

        uv run python check_models.py

| Your key | `LLM_PROVIDER` | `LLM_MODEL` | Key variable |
|---|---|---|---|
| OpenAI | `openai` | `gpt-4o-mini` | `OPENAI_API_KEY` |
| Claude | `anthropic` | `claude-haiku-5-5` | `ANTHROPIC_API_KEY` |

Embeddings are the same for everyone: `BAAI/bge-small-en-v1.5`, running on your
own machine. Claude has no embedding model, and a local one costs nothing per call.

`check_models.py` makes five small calls (chat, structured output, tool calling,
an image, and an embedding), well under a cent in total. The first run also
downloads the embedding model, about 135 MB. It must end with
`ALL 5 CHECKS PASSED`. Every FAIL line says what's wrong and what to do.

`check_gateway.py` is still here so old instructions don't break, but it only
runs `check_models.py`. If you copied the old `check_gateway.py` into your
repository, delete it.

**OpenAI retires `gpt-4o-mini` on 14 January 2027.** The replacement will be
announced before then. Keep the model name in `LLM_MODEL`, not in your code, so
switching is a one-line change.

## What is in here, and why

| Week | Carries |
|---|---|
| 1, 4, 5, 6, 9, 10 | `langchain`, `langgraph`, `langchain-openai`, `openai`, and for a Claude key `langchain-anthropic` and `anthropic` |
| 2, 3, 9, 10 | `faiss-cpu`, `chromadb` and `langchain-chroma` (the week 2 alternative), `rank-bm25`, `pypdf`, `sentence-transformers`, `langchain-huggingface` for the local embedding model |
| 3 | `langchain-classic` for `EnsembleRetriever`, `langchain-community` for `BM25Retriever` |
| 4 | `mcp` 2.0.0 |
| 7 | `opentelemetry-sdk`, console exporter only, no collector |
| 8 | `deepeval`, for faithfulness and answer relevancy and nothing else |
| 4, 9, 10 | `fastapi`, `uvicorn`, `httpx` for `fastapi.testclient` |
| 1 onwards | `streamlit`, optional, for a web interface instead of the terminal |

**`litellm` is deliberately absent.** The capstone's optional bonus is a LiteLLM
proxy, and it must run in its own environment. Installing `litellm[proxy]` here downgrades
`mcp` from 2.0.0 to 1.29.0, deletes `mcp.server.mcpserver` and breaks week 4.

**`fastmcp` is deliberately absent.** It requires `mcp` below 2.0, so adding it
downgrades the SDK the same way.

**`ragas` is deliberately absent.** The course uses DeepEval.

## Two downloads to get out of the way early

Both models run on your machine, so they download from Hugging Face on first use
and are cached after that, in `~/.cache/huggingface` (change it with `HF_HOME`).

    BAAI/bge-small-en-v1.5                  embeddings, weeks 2 to 10   about 135 MB
    cross-encoder/ms-marco-MiniLM-L-6-v2    reranker, week 3            about 90 MB

`check_models.py` downloads the embedding model on day 1. Run week 3's reranker
once early in that week rather than on the afternoon you need it. If a download
fails on a corporate network or VPN, try another network once, then post the
error in the channel.

**Disk.** It depends on your platform, because `sentence-transformers` needs
`torch` for both local models:

- **macOS and Windows:** measured on macOS arm64, `.venv` is 1.5 GB, mostly
  `torch`. Windows gets the same CPU-only build. Budget 2 GB of free disk.
- **Linux and WSL on x86_64:** the lockfile installs the GPU build of `torch`
  with its CUDA libraries, about 2.8 GB to download. Budget 8 GB of free disk.

The first `uv sync` on a cold cache can take several minutes, and longer on Linux.

## Changing it

Don't upgrade anything inside this lockfile without telling the instructor, and
never install something the others don't have. If a change is genuinely needed
mid-course, the programme team changes `pyproject.toml`, runs `uv lock`, re-runs
`verify_environment.py`, and reissues the files together.
