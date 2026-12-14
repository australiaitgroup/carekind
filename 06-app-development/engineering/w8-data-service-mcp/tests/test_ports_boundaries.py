"""第 05 步：检查接口（ports）和内存 fake 的依赖边界。

- ports 只用标准库和 carekind_w8.domain：不导入 MCP SDK、sqlite3、json、文件读取、W7 或 cli；
- fake 不读写文件、不连 SQLite、不调用 W7 或模型（只看 import，再加一次独立进程里的实际加载）。
在 W8 目录运行：.venv/bin/python -m unittest discover -s tests -v
"""

import ast
import subprocess
import sys
import unittest
from pathlib import Path

from carekind_w8 import ports

PORTS_DIR: Path = Path(ports.__file__).resolve().parent
FAKES_DIR: Path = Path(__file__).resolve().parent / "fakes"
W8_DIR: Path = Path(__file__).resolve().parent.parent

# 任何一个出现都说明接口或 fake 知道了数据存在哪里
STORAGE_OR_RUNTIME_MODULES: frozenset[str] = frozenset({
	"mcp", "sqlite3", "json", "csv", "pathlib", "io", "os", "shutil", "tempfile", "subprocess", "urllib", "http",
	"rag", "eval", "torch", "sentence_transformers", "openai", "carekind_w8.cli",
})
ALLOWED_PORT_IMPORTS: frozenset[str] = frozenset({
	"__future__", "dataclasses", "datetime", "types", "typing", "collections.abc",
	"carekind_w8.domain.errors", "carekind_w8.domain.models", "carekind_w8.ports.records",
})


def imported_modules(path: Path) -> list[str]:
	modules: list[str] = []
	for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
		if isinstance(node, ast.Import):
			modules += [alias.name for alias in node.names]
		elif isinstance(node, ast.ImportFrom):
			modules.append(node.module or "")
	return modules


def builtin_open_calls(path: Path) -> int:
	tree = ast.parse(path.read_text(encoding="utf-8"))
	return sum(
		1 for node in ast.walk(tree)
		if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open"
	)


def is_forbidden(module: str) -> bool:
	return any(module == name or module.startswith(name + ".") for name in STORAGE_OR_RUNTIME_MODULES)


class PortsBoundaryTest(unittest.TestCase):
	def test_ports_import_only_standard_types_and_domain(self) -> None:
		for path in sorted(PORTS_DIR.glob("*.py")):
			with self.subTest(file=path.name):
				self.assertEqual(sorted(set(imported_modules(path)) - ALLOWED_PORT_IMPORTS), [])

	def test_fakes_do_not_touch_files_databases_or_w7(self) -> None:
		for path in sorted(FAKES_DIR.glob("*.py")):
			with self.subTest(file=path.name):
				self.assertEqual([module for module in imported_modules(path) if is_forbidden(module)], [])
				self.assertEqual(builtin_open_calls(path), 0)

	def test_loading_ports_and_fakes_does_not_load_storage_modules(self) -> None:
		# -I 隔离用户环境，-B 不写 .pyc；在 W8 目录运行，让 tests.fakes 可以导入
		probe = (
			"import sys\n"
			"import carekind_w8.ports.interfaces, tests.fakes.memory_reading, tests.fakes.memory_writing\n"
			"names = ('mcp', 'sqlite3', 'rag', 'eval', 'torch', 'carekind_w8.cli')\n"
			"print(sorted(name for name in names if name in sys.modules))\n"
		)
		completed = subprocess.run(
			[sys.executable, "-I", "-B", "-c", f"import sys; sys.path.insert(0, {str(W8_DIR)!r})\n{probe}"],
			capture_output=True, text=True, check=True, cwd=W8_DIR,
		)
		self.assertEqual(completed.stdout.strip(), "[]")
