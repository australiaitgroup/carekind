"""第 09、10 步：service（含 create_draft、draft_body）只依赖 domain、ports、access；不打开 JSON、不运行 SQL、不导入 W7、MCP、adapters 或组装入口。"""

import subprocess
import sys
import unittest
from pathlib import Path

from carekind_w8 import services
from tests.test_ports_boundaries import builtin_open_calls, imported_modules

SERVICES_DIR: Path = Path(services.__file__).resolve().parent
W8_DIR: Path = Path(__file__).resolve().parents[2]
ALLOWED_PREFIXES: tuple[str, ...] = (
	"carekind_w8.domain.", "carekind_w8.ports.", "carekind_w8.access.", "carekind_w8.services.",
)
ALLOWED_STANDARD: frozenset[str] = frozenset({"collections.abc", "dataclasses", "hashlib", "typing"})
# hashlib 只给 draft_body 算转录原文的 SHA-256（第 10 步）


class ServicesBoundaryTest(unittest.TestCase):
	def test_services_import_only_domain_ports_access(self) -> None:
		for path in sorted(SERVICES_DIR.glob("*.py")):
			with self.subTest(file=path.name):
				outside = [module for module in imported_modules(path)
					if module not in ALLOWED_STANDARD and not module.startswith(ALLOWED_PREFIXES)]
				self.assertEqual(outside, [])
				self.assertEqual(builtin_open_calls(path), 0)

	def test_loading_services_does_not_load_storage_mcp_or_w7(self) -> None:
		# 不查 json：第 04 步 domain.models 用它算请求指纹（不读文件）；service 自己不导入 json 由上一项静态检查保证
		probe = (
			"import sys\n"
			"import carekind_w8.services.resident_context, carekind_w8.services.shift_tasks\n"
			"import carekind_w8.services.policy_search, carekind_w8.services.responses\n"
			"import carekind_w8.services.create_draft, carekind_w8.services.draft_body\n"
			"names = ('sqlite3', 'mcp', 'rag', 'eval', 'torch', 'carekind_w8.adapters', 'carekind_w8.cli',"
			" 'carekind_w8.wiring')\n"
			"print(sorted(name for name in names if name in sys.modules))\n"
		)
		completed = subprocess.run([sys.executable, "-I", "-B", "-c", probe],
			capture_output=True, text=True, check=True, cwd=W8_DIR)
		self.assertEqual(completed.stdout.strip(), "[]")

	def test_wiring_does_not_load_model_until_policy_search(self) -> None:
		probe = (
			"import sys\n"
			"import carekind_w8.wiring\n"
			"print(sorted(name for name in ('torch', 'sentence_transformers', 'mcp') if name in sys.modules))\n"
		)
		completed = subprocess.run([sys.executable, "-I", "-B", "-c", probe],
			capture_output=True, text=True, check=True, cwd=W8_DIR)
		self.assertEqual(completed.stdout.strip(), "[]")


if __name__ == "__main__":
	unittest.main()
