"""第 08 步：身份、权限、审计规则（carekind_w8.access）是纯规则，不知道数据存在哪里。

只允许导入标准库类型工具、carekind_w8.domain、carekind_w8.ports 和 access 自己；
不导入 SQLite、JSON、文件读取、MCP、W7、adapters 或 cli。静态看 import，再在独立进程里看实际加载了什么。
"""

import subprocess
import sys
import unittest
from pathlib import Path

from carekind_w8 import access
from tests.test_ports_boundaries import builtin_open_calls, imported_modules

ACCESS_DIR: Path = Path(access.__file__).resolve().parent
W8_DIR: Path = Path(__file__).resolve().parents[2]
ALLOWED_PREFIXES: tuple[str, ...] = (
	"carekind_w8.domain.", "carekind_w8.ports.", "carekind_w8.access.",
)
ALLOWED_STANDARD: frozenset[str] = frozenset({"collections.abc", "dataclasses", "typing"})


class AccessBoundaryTest(unittest.TestCase):
	def test_access_imports_only_domain_ports_and_itself(self) -> None:
		for path in sorted(ACCESS_DIR.glob("*.py")):
			with self.subTest(file=path.name):
				outside = [module for module in imported_modules(path)
					if module not in ALLOWED_STANDARD and not module.startswith(ALLOWED_PREFIXES)]
				self.assertEqual(outside, [])
				self.assertEqual(builtin_open_calls(path), 0)

	def test_loading_access_does_not_load_storage_mcp_or_w7(self) -> None:
		# 不查 json：第 04 步 domain.models 用它算请求指纹（不读文件）；access 自己不导入 json 由上一项静态检查保证
		probe = (
			"import sys\n"
			"import carekind_w8.access.identity, carekind_w8.access.permissions\n"
			"import carekind_w8.access.source_checks, carekind_w8.access.audit\n"
			"names = ('sqlite3', 'mcp', 'rag', 'eval', 'torch', 'carekind_w8.adapters', 'carekind_w8.cli')\n"
			"print(sorted(name for name in names if name in sys.modules))\n"
		)
		completed = subprocess.run([sys.executable, "-I", "-B", "-c", probe],
			capture_output=True, text=True, check=True, cwd=W8_DIR)
		self.assertEqual(completed.stdout.strip(), "[]")


if __name__ == "__main__":
	unittest.main()
