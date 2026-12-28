"""D18. pytest harness skeleton issued with week 8. Participants fill in run_case."""
import json, pathlib, pytest

CASES = json.loads((pathlib.Path(__file__).parent / "golden.json").read_text())["cases"] \
        if (pathlib.Path(__file__).parent / "golden.json").exists() else []

def run_case(case) -> dict:
    """Participants implement this against their own system. It must return:
       {"answer": str, "doc_ids": [str], "tool_calls": [{"name","args"}],
        "refused": bool, "asked": bool, "gate_decisions": [str]}"""
    raise NotImplementedError

def ids(cs): return [c["id"] for c in cs]

@pytest.mark.parametrize("case", CASES, ids=ids(CASES))
def test_retrieval(case):
    want = case["expect"].get("doc_ids")
    if not want: pytest.skip("no retrieval expectation")
    got = run_case(case)["doc_ids"]
    assert set(want) & set(got), f"expected any of {want}, got {got}"

@pytest.mark.parametrize("case", CASES, ids=ids(CASES))
def test_tool_selection(case):
    want = case["expect"].get("tool_calls")
    if not want: pytest.skip("no tool expectation")
    got = {t["name"] for t in run_case(case)["tool_calls"]}
    assert {t["name"] for t in want} <= got

@pytest.mark.parametrize("case", CASES, ids=ids(CASES))
def test_refusal(case):
    if not case["expect"].get("must_refuse"): pytest.skip("not a refusal case")
    assert run_case(case)["refused"] is True

@pytest.mark.slow
@pytest.mark.parametrize("case", CASES, ids=ids(CASES))
def test_faithfulness(case):
    pytest.skip("judged tier: implement with DeepEval in week 8")
