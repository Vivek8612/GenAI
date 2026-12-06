"""Run with:  python -m unittest discover -s tests -v   (no API key needed)."""
import os
import shutil
import tempfile
import unittest

from agent.config import AgentConfig
from agent.core import CodeAgent
from agent.llm import ScriptedLLM
from agent.tools import ToolBox

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.ws = os.path.join(self.tmp, "proj")
        shutil.copytree(os.path.join(HERE, "sample_project"), self.ws)
        self.cfg = AgentConfig(workspace_root=self.ws, trace_dir=os.path.join(self.tmp, "traces"))

    def tearDown(self):
        shutil.rmtree(self.tmp)


class ToolTests(Base):
    def test_detect_unity(self):
        self.assertTrue(ToolBox(self.cfg).call("detect_engine", {}).startswith("unity"))

    def test_search_finds_class(self):
        out = ToolBox(self.cfg).call("search_code", {"query": r"class Bullet\b"})
        self.assertIn("Assets/Scripts/Bullet.cs:3", out)

    def test_path_escape_blocked(self):
        out = ToolBox(self.cfg).call("read_file", {"path": "../../etc/passwd"})
        self.assertTrue(out.startswith("BLOCKED"))

    def test_read_marks_untrusted(self):
        out = ToolBox(self.cfg).call("read_file", {"path": "Assets/Scripts/Weapon.cs"})
        self.assertIn("<untrusted_file_content>", out)

    def test_write_denied_without_approval(self):
        out = ToolBox(self.cfg).call("write_file", {"path": "Assets/Scripts/X.cs", "content": "class X{}", "reason": "t"})
        self.assertTrue(out.startswith("REJECTED"))
        self.assertFalse(os.path.exists(os.path.join(self.ws, "Assets/Scripts/X.cs")))

    def test_secret_blocked(self):
        box = ToolBox(self.cfg, approve=lambda k, d: True)
        out = box.call("write_file", {"path": "Assets/Scripts/Net.cs",
                                      "content": 'const string api_key = "sk-1234567890abcdef";', "reason": "t"})
        self.assertTrue(out.startswith("BLOCKED"))

    def test_command_allow_list(self):
        box = ToolBox(self.cfg, approve=lambda k, d: True)
        self.assertTrue(box.call("run_command", {"command": "rm -rf /"}).startswith("BLOCKED"))
        self.assertTrue(box.call("run_command", {"command": "dotnet build; rm x"}).startswith("BLOCKED"))

    def test_missing_args_message(self):
        self.assertIn("missing required", ToolBox(self.cfg).call("read_file", {}))

    def test_schemas_valid(self):
        names = [s["function"]["name"] for s in ToolBox(self.cfg).schemas()]
        self.assertIn("write_file", names)


class LoopTests(Base):
    def test_full_react_run_writes_file(self):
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
        self.cfg.max_steps = 5
        llm = ScriptedLLM([{"tool": "list_files", "args": {"pattern": "*.cs"}}])   # repeats forever
        agent = CodeAgent(llm, self.cfg)
        out = agent.run("loop")
        self.assertEqual(out["status"], "stopped")
        self.assertTrue(any("LOOP GUARD" in str(m.get("content")) for m in agent.history))

    def test_invalid_json_args_recoverable(self):
        llm = ScriptedLLM([{"tool": "read_file", "args": {"__invalid_json__": "{bad"}}, {"answer": "ok"}])
        agent = CodeAgent(llm, self.cfg)
        self.assertEqual(agent.run("x")["status"], "ok")
        self.assertTrue(any("not valid JSON" in str(m.get("content")) for m in agent.history))


if __name__ == "__main__":
    unittest.main()
