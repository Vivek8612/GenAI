"""Verify the issued environment. 40 checks, exits non-zero on failure.

    uv run python verify_environment.py

The first check makes sure this is running in the course environment, not plain
python or an IDE's own interpreter, and asks uv whether that environment has every
package in uv.lock at the locked version. Every other check is an
API the course actually calls, not just an import of the top-level package. A
version number proves the wheel is present; these prove the thing week N asks
for still exists in it. No check calls a model or needs a key: check_models.py
does that.
"""
import importlib.metadata as md, os, pathlib, shutil, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent
ok, bad = [], []
def check(label, fn):
    try:
        r = fn(); ok.append(f"PASS  {label}  {r if r else ''}")
    except Exception as e:
        bad.append(f"FAIL  {label}  {type(e).__name__}: {e}")

class WrongInterpreter(RuntimeError):
    pass

def in_sync():
    # "No module named 'jsonpatch'" has two causes. Usually the script ran outside the
    # course environment (plain python, an IDE's Run button, conda). Less often an
    # install didn't finish. This finds either before anything else does.
    venv = pathlib.Path(os.environ.get("UV_PROJECT_ENVIRONMENT") or HERE / ".venv").resolve()
    if pathlib.Path(sys.prefix).resolve() != venv:
        raise WrongInterpreter(f"this ran on {sys.executable}, not the course environment in {venv}")
    uv = shutil.which("uv")
    if not uv:
        raise RuntimeError("uv isn't on PATH, so the environment can't be compared with uv.lock")
    # --inexact: extra packages, such as Appendix A's, are fine. Missing or wrong ones aren't.
    r = subprocess.run([uv, "sync", "--locked", "--check", "--inexact", "--project", str(HERE)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        detail = [l.strip() for l in (r.stdout + r.stderr).splitlines()
                  if l.strip().startswith(("+", "-", "error"))]
        raise RuntimeError("doesn't match uv.lock: " + "; ".join(detail[:6]))
    return "matches uv.lock"
check("environment in sync", in_sync)

for p in ["langchain","langgraph","langchain-openai","langchain-anthropic","langchain-community",
          "langchain-classic","langchain-huggingface","openai","anthropic","faiss-cpu","rank-bm25","pypdf","sentence-transformers","mcp",
          "opentelemetry-sdk","fastapi","uvicorn","pydantic","pytest","httpx","torch","transformers","deepeval"]:
    check(f"version {p}", lambda p=p: md.version(p))

# The APIs the guide asserts, week by week.
def w1():
    from langchain.agents import create_agent; return "create_agent importable"
def w1b():
    import langchain.agents as a
    for gone in ("AgentExecutor","initialize_agent"):
        if hasattr(a, gone): raise AssertionError(f"{gone} still present")
    return "AgentExecutor/initialize_agent absent, as documented"
def w1c():
    # For participants whose key is a Claude Console key.
    from anthropic.resources.messages import Messages
    from langchain_anthropic import ChatAnthropic
    if not hasattr(Messages, "parse"): raise AssertionError("anthropic messages.parse missing")
    return "ChatAnthropic + anthropic messages.parse"
def w2():
    from langchain_community.vectorstores import FAISS
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from langchain_community.document_loaders import PyPDFLoader
    return "FAISS + splitter + PyPDFLoader"
def w2b():
    # Chroma, the week 2 alternative to FAISS. In memory, with a deterministic
    # fake embedding: no network, no API key, nothing written to disk.
    import os; os.environ["ANONYMIZED_TELEMETRY"] = "False"
    import chromadb
    from chromadb.config import Settings
    from langchain_chroma import Chroma
    from langchain_core.embeddings import DeterministicFakeEmbedding
    db = Chroma("verify_environment", embedding_function=DeterministicFakeEmbedding(size=16),
                client=chromadb.EphemeralClient(Settings(anonymized_telemetry=False)))
    db.add_texts(["Refunds are paid within 14 days.", "Parcels ship within 2 working days."])
    hit = db.similarity_search("Parcels ship within 2 working days.", k=1)[0].page_content
    db.delete_collection()
    if not hit.startswith("Parcels"): raise AssertionError(f"wrong nearest text: {hit!r}")
    return f"in-memory Chroma add + similarity_search, chromadb {md.version('chromadb')}"
def w2c():
    # The course embedding model runs locally. This imports the class only: the
    # model itself downloads on first use, and check_models.py does that.
    from langchain_huggingface import HuggingFaceEmbeddings
    return "HuggingFaceEmbeddings importable"
def w3a():
    from langchain_community.retrievers import BM25Retriever; return "BM25 from community"
def w3b():
    from langchain_classic.retrievers import EnsembleRetriever; return "Ensemble from classic"
def w3c():
    from sentence_transformers import CrossEncoder; return "CrossEncoder importable"
def w4a():
    from mcp.server.mcpserver import MCPServer; return "MCPServer from mcp.server.mcpserver"
def w4b():
    import importlib
    try: importlib.import_module("mcp.server.fastmcp")
    except ModuleNotFoundError: return "mcp.server.fastmcp absent, as documented"
    raise AssertionError("fastmcp module present, guide says removed")
def w5():
    from langgraph.graph import StateGraph, START, END
    from langgraph.types import interrupt, Command
    from langgraph.checkpoint.memory import InMemorySaver
    return "graph + interrupt + Command + InMemorySaver"
def w7():
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter
    return "tracer provider + console exporter"
def w8():
    from deepeval.metrics import FaithfulnessMetric, AnswerRelevancyMetric
    from deepeval.test_case import LLMTestCase
    return "faithfulness + answer relevancy"
def w9():
    from fastapi.testclient import TestClient; return "TestClient (needs httpx)"
def gw():
    # The capstone's optional bonus runs a LiteLLM proxy in its own environment. Installed here, it
    # downgrades mcp and breaks week 4.
    import importlib
    try: importlib.import_module("litellm")
    except ModuleNotFoundError: return "litellm absent, as documented (the optional capstone proxy has its own env)"
    raise AssertionError("litellm present in course env, would downgrade mcp")

for label, fn in [("week1 create_agent",w1),("week1 removed APIs",w1b),("week1 Claude",w1c),
                  ("week2 ingest",w2),("week2 Chroma",w2b),("week2 local embeddings",w2c),("week3 BM25",w3a),("week3 Ensemble",w3b),("week3 CrossEncoder",w3c),
                  ("week4 MCPServer",w4a),("week4 fastmcp gone",w4b),("week5 interrupt",w5),
                  ("week7 otel",w7),("week8 deepeval",w8),("week9 TestClient",w9),("litellm isolation",gw)]:
    check(label, fn)

print("\n".join(ok)); print()
if bad:
    print("\n".join(bad))
    if any("WrongInterpreter" in b for b in bad):
        print(f"\nRun it with uv, from {HERE}:\n    uv run python verify_environment.py\n"
              f"not with plain python or your editor's Run button.")
    elif any("ImportError" in b or "ModuleNotFound" in b or "uv.lock" in b for b in bad):
        print(f"\nA package is missing or out of date. Don't pip install it. From {HERE}, run:\n"
              f"    uv sync --locked\nthen run this again. If it still fails, post every FAIL line in the channel.")
    sys.exit(1)
print(f"ALL {len(ok)} CHECKS PASSED")
