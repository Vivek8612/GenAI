# AI Engineering, your bundle

Reissued 22 December 2026, together with the participant guide updated the same day. The
participant FAQ is in this folder: `AI_Engineering_Participant_FAQ_2026-12-22.pdf`. Use this
bundle and delete any earlier one, including any `AI_Engineering_Course_Prereq_Bundle`.

**There is no course gateway.** You use your own API key: an OpenAI key from your own
account at platform.openai.com. This cohort learns with OpenAI models: a Claude key from
the Claude Console also works with the bundle, but isn't supported. Anything in an earlier
bundle or post that mentions `course-model`, `course-embeddings` or `check_gateway.py`
is out of date.

## What's in here

| Folder | Week | What it is |
|---|---|---|
| `student-environment/` | day 1 | The `pyproject.toml` and lockfile for the whole cohort, a verifier, `check_models.py` for your key, and `.env.example` |
| `repo-skeleton/` | day 1 | How to lay out your GitLab repository: two codebases that grow week by week, and the eight assignment folders for your write-ups |
| `programme/corpus/` | 2 | The 45 documents your assistant answers from. Everyone uses the same set. `metadata.json` describes the other 45 files: don't index it as a document, join its fields onto your chunks by filename |
| `programme/sealed/` | 3 | The 10 sealed questions, common to the cohort. Expected answers are withheld until you submit |
| `programme/parsing/` | 3 | A reference parser, including the route for a scan with no text layer. Its vision route uses your own key, OpenAI or Claude |
| `programme/hard_documents/` | 3 | Documents that resist parsing: tables, two columns, a skewed scan. **Treat them as untrusted.** `supplier-notice-2026.md` is a deliberate prompt-injection test for week 6 and the capstone |
| `programme/mcp_example/` | 4 | A working MCP server, two clients, and `agent_tools.py`, which turns the server's tools into tools for `create_agent` |
| `programme/fixtures/` | 4 | Orders, customers and booking services, with failure injection. `refund_service.py` is the idempotent refund service for Appendix A |
| `programme/security/` | 6 | A worked policy file and eight adversarial cases |
| `common/` | 2 and 7 | The price table and a spend ledger. Every course model is priced, and an unpriced name raises an error |
| `programme/schemas/` | 8 | The golden-case schema and a pytest harness skeleton |

The capstone's seed requests come in a separate pack, `AI_Engineering_Capstone_Pack_issue-week-9.zip`.

## Day one

Set up your repository as `repo-skeleton/README.md` describes, then from its root:

    uv sync --locked
    uv run python verify_environment.py

The verifier runs 40 checks, and each one is an API this course actually calls rather
than just a package that imported. The first run after installing can take a couple of
minutes before it prints anything. The first check catches the two usual causes of
`No module named ...`: running with plain `python` or your editor's Run button instead
of `uv run`, and an install that didn't finish. Each FAIL says which, and what to run.

Then copy `.env.example` to `.env`, fill in your provider, model and key, and run:

    uv run python check_models.py

It must end with `ALL 5 CHECKS PASSED`. Every FAIL line says what's wrong and what to do.

**If either doesn't pass, say so in the channel straight away** rather than working
around it.

## Models

| Your key | `LLM_PROVIDER` | `LLM_MODEL` | Key variable |
|---|---|---|---|
| OpenAI | `openai` | `gpt-4o-mini` | `OPENAI_API_KEY` |
| Claude | `anthropic` | `claude-haiku-5-5` | `ANTHROPIC_API_KEY` |

Embeddings are the same for everyone, whichever key you have: `BAAI/bge-small-en-v1.5`,
running on your own machine through `langchain-huggingface`. Claude has no embedding
model, and a local one costs nothing per call. If you already built a week 2 index with
OpenAI's `text-embedding-3-small`, you may keep it: set `EMBEDDING_PROVIDER=openai` and
`EMBEDDING_MODEL=text-embedding-3-small` in `.env`, which needs an OpenAI key. Never mix
two embedding models in one index.

Keep the model name in `.env`, not in your code. OpenAI retires `gpt-4o-mini` on
14 January 2027, and the replacement will be announced before then.

Your key comes from your own account, so its rate limit and spending limit are yours. Set
a low monthly spending limit. Don't put model calls in a loop to test a rate limit or to
load-test anything: it only spends your own budget.

With a Claude key, read replies with `.text` rather than `.content`, and don't set
`temperature`. The guide's library table has the details.

## Running the scripts in this bundle

The bundle has no environment of its own: its scripts run in your repository's. Run
them from the root of your repository with `uv run`, giving the path to the bundle. In
the commands below, `<bundle>` is wherever you unzipped `AI_Engineering_Student_Bundle`,
for example `~/Downloads/AI_Engineering_Student_Bundle`, or in PowerShell
`$HOME\Downloads\AI_Engineering_Student_Bundle`. Run from inside the bundle, or with
plain `python`, they fail with `No module named ...`.

The reference parser and the MCP example give their own commands in their READMEs. The
fixture services:

    uv run uvicorn --app-dir <bundle>/programme/fixtures orders_service:app    --port 8101
    uv run uvicorn --app-dir <bundle>/programme/fixtures customers_service:app --port 8102
    uv run uvicorn --app-dir <bundle>/programme/fixtures booking_service:app   --port 8103
    uv run uvicorn --app-dir <bundle>/programme/fixtures refund_service:app    --port 8105   # Appendix A only

Failure injection: `ORDERS_FAIL=503`, `ORDERS_FAIL=flaky`, `ORDERS_FAIL=timeout` (waits
`ORDERS_TIMEOUT_SECONDS`, 10 by default), `CUSTOMERS_FAIL=503`, `BOOKING_FAIL=503`, and
`REFUND_FAIL` or `REFUND_TIMEOUT` for the refund service. On macOS or Linux, put the
setting in front of the command: `ORDERS_FAIL=503 uv run uvicorn ...`. In PowerShell,
set it first with `$env:ORDERS_FAIL="503"`, then run the command, and clear it with
`Remove-Item Env:ORDERS_FAIL`.

## Two downloads worth knowing about

Both local models download from Hugging Face on first use and are cached after that.
`check_models.py` fetches the embedding model on day 1, about 135 MB. Week 3's reranker
is about 90 MB: run that pass once early in the week rather than on the afternoon you
need it. A warning that you should set `HF_TOKEN` for higher rate limits is harmless:
neither model needs a token. So is the "Loading weights" progress bar.

## Changed on 22 December

- **The FAQ is in the bundle**, as `AI_Engineering_Participant_FAQ_2026-12-22.pdf`.
- **Your key comes from your own account**, not a shared project. The README, `.env.example`
  and the messages in `check_models.py` now say so.
- **The skeleton's write-up folders are named `Assignment 1` to `Assignment 8`**, like the
  folders already in your GitLab repository, so copying the skeleton adds no new folders.
- Nothing else changed. The lockfile and the corpus are as on 25 November, and the scripts
  changed only in their wording. If your setup already passes both checks, keep it.

## If you had the 17 November bundle

- **There is no gateway.** Use your own key and `.env`, as above. `course-model`,
  `course-embeddings` and the gateway URL are not used anywhere in the course.
- **`check_models.py` replaces `check_gateway.py`**, and checks chat, structured output,
  tool calling, an image and embeddings for either provider. Delete the old
  `check_gateway.py` from your repository root.
- **Take the gateway settings out of any code you've written.** Remove `base_url=...`,
  `api_key=...` and `check_embedding_ctx_length=False`. Replace `model="course-model"`
  with `model=os.getenv("LLM_MODEL")`, or use `chat_model()` from the skeleton's
  `app/llm.py`. Don't just delete it: LangChain then quietly falls back to an old default
  model. Replace the `course-embeddings` embedder with `HuggingFaceEmbeddings`, or
  `embeddings()` from `app/llm.py`. Keep `load_dotenv()`, so your key and model come
  from `.env`.
- **The lockfile adds `anthropic`, `langchain-anthropic` and `langchain-huggingface`.**
  No version already in it moved. Copy the six files listed in
  `student-environment/README.md` into your repository again, replacing the old ones,
  and run `uv sync --locked`.
- **The verifier now runs 40 checks**, starting with whether it's running in the course
  environment and whether that matches the lockfile. A missing package such as
  `jsonpatch` shows up there with the fix.
- **`common/prices.json` was wrong about `gpt-4o-mini`.** It listed $0.075 and $0.30 per
  million tokens, which is half the real price. It now lists $0.15 and $0.60, and prices
  `claude-haiku-5-5` and the local embedding model.
- **`repo-skeleton/` is new**, and shows the repository layout to use with your GitLab
  assignment folders.
- **The reference parser's vision route works with a Claude key too.**
- **The participant guide was revised the same day**: the overview, weeks 1, 2, 3, 4,
  6, 7 and 8, and the capstone. The biggest change for week 2: embed with the local
  model, not through an API.
