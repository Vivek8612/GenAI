"""Run with: python -m unittest discover -s tests -v (no API key needed)."""
# os builds cross-platform paths and checks the temporary workspace.
import os
# shutil copies and removes sample project directories.
import shutil
# tempfile creates isolated directories for each test case.
import tempfile
# unittest defines the test runner and assertions.
import unittest

# AgentConfig supplies temporary workspace and trace settings.
from agent.config import AgentConfig
# CodeAgent executes the ReAct loop used by production and tests.
from agent.core import CodeAgent
# ScriptedLLM provides deterministic tool and answer sequences.
from agent.llm import ScriptedLLM
# ToolBox exposes the tool implementations under test.
from agent.tools import ToolBox

# HERE locates the repository folder relative to this test file.
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Base(unittest.TestCase):
    def setUp(self):
        # Create a new temporary root for this test.
        self.tmp = tempfile.mkdtemp()
        # Place an isolated copy of the sample project below that root.
        self.ws = os.path.join(self.tmp, "proj")
        shutil.copytree(os.path.join(HERE, "sample_project"), self.ws)
        # Configure the agent to use the isolated workspace and trace location.
        self.cfg = AgentConfig(workspace_root=self.ws, trace_dir=os.path.join(self.tmp, "traces"))

    def tearDown(self):
        # Remove all temporary files after the test.
        # Temporary-directory cleanup is best-effort on Windows/locked environments.
        shutil.rmtree(self.tmp, ignore_errors=True)


class ToolTests(Base):
    def test_detect_unity(self):
        # Verify Unity marker detection in a copied Unity project.
        self.assertTrue(ToolBox(self.cfg).call("detect_engine", {}).startswith("unity"))

    def test_search_finds_class(self):
        # Verify regex search reports the exact sample Bullet line.
        out = ToolBox(self.cfg).call("search_code", {"query": r"class Bullet\b"})
        self.assertIn("Assets/Scripts/Bullet.cs:", out)

    def test_path_escape_blocked(self):
        # Verify relative path escape attempts are rejected.
        out = ToolBox(self.cfg).call("read_file", {"path": "../../etc/passwd"})
        self.assertTrue(out.startswith("BLOCKED"))

    def test_read_marks_untrusted(self):
        # Verify read_file wraps source content as untrusted data.
        out = ToolBox(self.cfg).call("read_file", {"path": "Assets/Scripts/Weapon.cs"})
        self.assertIn("<untrusted_file_content>", out)

    def test_write_denied_without_approval(self):
        # Verify default approval settings deny writes and produce no file.
        out = ToolBox(self.cfg).call("write_file", {"path": "Assets/Scripts/X.cs", "content": "class X{}", "reason": "t"})
        self.assertTrue(out.startswith("REJECTED"))
        self.assertFalse(os.path.exists(os.path.join(self.ws, "Assets/Scripts/X.cs")))

    def test_secret_blocked(self):
        # Approve the call but require secret scanning to block it.
        box = ToolBox(self.cfg, approve=lambda k, d: True)
        out = box.call("write_file", {"path": "Assets/Scripts/Net.cs",
                                      "content": 'const string api_key = "sk-1234567890abcdef";', "reason": "t"})
        self.assertTrue(out.startswith("BLOCKED"))

    def test_command_allow_list(self):
        # Verify shell tricks and non-allow-listed commands are blocked.
        box = ToolBox(self.cfg, approve=lambda k, d: True)
        self.assertTrue(box.call("run_command", {"command": "rm -rf /"}).startswith("BLOCKED"))
        self.assertTrue(box.call("run_command", {"command": "dotnet build; rm x"}).startswith("BLOCKED"))

    def test_missing_args_message(self):
        # Verify required-argument validation returns a model-readable error.
        self.assertIn("missing required", ToolBox(self.cfg).call("read_file", {}))

    def test_schemas_valid(self):
        # Verify the generated function schemas include write_file.
        names = [s["function"]["name"] for s in ToolBox(self.cfg).schemas()]
        self.assertIn("write_file", names)


class LoopTests(Base):
    def test_full_react_run_writes_file(self):
        # Script a detect, template, write, and final-answer sequence.
        llm = ScriptedLLM([
            {"tool": "detect_engine"},
            {"tool": "get_template", "args": {"engine": "unity", "pattern": "object_pool"}},
            {"tool": "write_file", "args": {"path": "Assets/Scripts/BulletPool.cs",
                                            "content": "public class BulletPool {}", "reason": "pool"}},
            {"answer": "Done"},
        ])
        out = CodeAgent(llm, self.cfg, approve=lambda k, d: True).run("Add a bullet pool")
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["files_written"], ["Assets/Scripts/BulletPool.cs"])
        self.assertTrue(os.path.exists(os.path.join(self.ws, "Assets/Scripts/BulletPool.cs")))
        self.assertTrue(os.path.exists(out["trace"]))

    def test_loop_guard_and_step_limit(self):
        # Set a low step limit and repeat one tool call forever.
        self.cfg.max_steps = 5
        llm = ScriptedLLM([{"tool": "list_files", "args": {"pattern": "*.cs"}}])   # repeats forever
        agent = CodeAgent(llm, self.cfg)
        out = agent.run("loop")
        self.assertEqual(out["status"], "stopped")
        self.assertTrue(any("LOOP GUARD" in str(m.get("content")) for m in agent.history))

    def test_invalid_json_args_recoverable(self):
        # Inject malformed JSON arguments and verify the next answer can finish normally.
        llm = ScriptedLLM([{"tool": "read_file", "args": {"__invalid_json__": "{bad"}}, {"answer": "ok"}])
        agent = CodeAgent(llm, self.cfg)
        self.assertEqual(agent.run("x")["status"], "ok")
        self.assertTrue(any("not valid JSON" in str(m.get("content")) for m in agent.history))


if __name__ == "__main__":
    unittest.main()
