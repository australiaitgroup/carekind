"""第 07 步：W7 路径和导入管理（w7_loader）的测试。

同名冲突、"导入时不加载模型"、"换工作目录"都在独立子进程里跑（-I：不读环境变量、不把当前目录放进 sys.path），
这样故意制造的假 rag / eval 不会污染测试进程。子进程不加载向量模型，也不检索。
"""

import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

from carekind_w8.adapters import w7_loader
from carekind_w8.adapters.w7_loader import W7_DIR, W8_DIR, load_w7_modules
from carekind_w8.ports.records import DataAccessError

# 在子进程里执行的片段：最后一行打印 JSON，测试只读这一行
PROBE_HEADER: str = "import json, sys\nfrom carekind_w8.adapters.w7_loader import load_w7_modules, W7_DIR\n"


def run_probe(body: str, cwd: Path) -> dict:
	completed = subprocess.run(
		[sys.executable, "-I", "-c", PROBE_HEADER + body], cwd=cwd, capture_output=True, text=True, timeout=120,
	)
	if completed.returncode != 0:
		raise AssertionError(f"子进程失败：{completed.stderr[-800:]}")
	return json.loads(completed.stdout.strip().splitlines()[-1])


def w7_python_files() -> set[str]:
	"""W7 rag/ 和 eval/ 下的全部文件（包括可能新出现的 __pycache__）。"""
	return {str(path.relative_to(W7_DIR)) for folder in ("rag", "eval") for path in (W7_DIR / folder).rglob("*")}


class W7PathTest(unittest.TestCase):
	def temporary_directory(self) -> Path:
		return Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step07-")))

	def test_w7_dir_is_the_sibling_of_w8(self) -> None:
		self.assertEqual(W7_DIR, W8_DIR.parent / "w7-policy-rag")
		self.assertTrue((W7_DIR / "rag" / "retrieve.py").is_file())
		self.assertTrue((W8_DIR / "pyproject.toml").is_file())

	def test_location_does_not_depend_on_working_directory(self) -> None:
		body = (
			"modules = load_w7_modules()\n"
			"print(json.dumps({'w7': str(W7_DIR), 'retrieve': modules.retrieve_module.__file__}))\n"
		)
		result = run_probe(body, self.temporary_directory())
		self.assertEqual(Path(result["w7"]), W7_DIR)
		self.assertTrue(Path(result["retrieve"]).resolve().is_relative_to(W7_DIR.resolve()))

	def test_importing_the_bridge_loads_no_model_and_no_w7(self) -> None:
		body = (
			"from carekind_w8.adapters.w7_policy import W7PolicySearch\n"
			"W7PolicySearch()\n"
			"heavy = ['torch', 'sentence_transformers', 'transformers', 'rag', 'eval']\n"
			"print(json.dumps(sorted(name for name in heavy if name in sys.modules)))\n"
		)
		self.assertEqual(run_probe(body, self.temporary_directory()), [])


class W7ImportConflictTest(unittest.TestCase):
	def temporary_directory(self) -> Path:
		return Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step07-")))

	def probe_failure(self, setup: str) -> dict:
		body = setup + (
			"from carekind_w8.ports.records import DataAccessError\n"
			"try:\n\tload_w7_modules()\n\tprint(json.dumps({'error': None}))\n"
			"except DataAccessError as error:\n\tprint(json.dumps({'error': error.cause_category}))\n"
		)
		return run_probe(body, self.temporary_directory())

	def test_foreign_rag_package_on_sys_path_is_rejected(self) -> None:
		other = self.temporary_directory()
		(other / "rag").mkdir()
		(other / "rag" / "__init__.py").write_text("", encoding="utf-8")
		result = self.probe_failure(f"sys.path.append({str(other)!r})\n")
		self.assertIn("同名模块冲突", result["error"])

	def test_foreign_module_already_imported_is_rejected(self) -> None:
		setup = "import types\nsys.modules['eval'] = types.ModuleType('eval')\nsys.modules['eval'].__file__ = '/elsewhere/eval.py'\n"
		self.assertIn("同名模块冲突", self.probe_failure(setup)["error"])

	def test_missing_w7_directory_is_reported(self) -> None:
		with self.assertRaises(DataAccessError) as caught:
			load_w7_modules(self.temporary_directory())
		self.assertIn("找不到 W7", str(caught.exception))


class W7ImportReuseTest(unittest.TestCase):
	def test_second_load_in_the_same_process_reuses_modules(self) -> None:
		first = load_w7_modules()
		second = load_w7_modules()
		self.assertIs(first, second)
		self.assertIs(sys.modules["rag.retrieve"], first.retrieve_module)
		for name in ("rag.retrieve", "rag.embed", "rag.build_index", "eval.contract"):
			self.assertTrue(Path(sys.modules[name].__file__).resolve().is_relative_to(W7_DIR.resolve()), name)

	def test_replaced_module_is_not_silently_reused(self) -> None:
		load_w7_modules()
		original = sys.modules["eval.contract"]
		impostor = types.ModuleType("eval.contract")
		impostor.__file__ = "/elsewhere/eval/contract.py"
		sys.modules["eval.contract"] = impostor
		try:
			with self.assertRaises(DataAccessError) as caught:
				load_w7_modules()
			self.assertIn("同名模块冲突", str(caught.exception))
		finally:
			sys.modules["eval.contract"] = original

	def test_loading_writes_nothing_into_w7(self) -> None:
		before = w7_python_files()
		body = "load_w7_modules()\nprint(json.dumps(sorted(m for m in sys.modules if m.split('.')[0] in ('rag', 'eval'))))\n"
		modules = run_probe(body, W8_DIR)
		self.assertIn("rag.retrieve", modules)
		self.assertEqual(w7_python_files(), before)
		self.assertEqual([path for path in before if "__pycache__" in path], [])

	def test_loader_is_the_only_w8_file_touching_sys_path(self) -> None:
		# cli/doctor.py（第 02 步）只把同样的探测代码交给独立子进程执行，不改本进程的 sys.path
		package_dir = Path(w7_loader.__file__).resolve().parents[1]
		touching = sorted(
			str(path.relative_to(package_dir)) for path in package_dir.rglob("*.py")
			if "sys.path" in path.read_text(encoding="utf-8")
		)
		self.assertEqual(touching, ["adapters/w7_loader.py", "cli/doctor.py"])


if __name__ == "__main__":
	unittest.main()
