"""第 06、07 步：检查真实实现的依赖方向。

- adapters 只用标准库、carekind_w8.domain、carekind_w8.ports 和自己；不用 import 语句导入 MCP、W7（rag/eval）、模型或 cli；
  第 07 步的 W7 模块只由 w7_loader.py 在运行时用 importlib 导入（见 test_w7_loader.py），模型由 W7 自己的 embed.py 加载；
- domain 和 ports 不能反过来导入 adapters（依赖方向：外层 → ports → domain）。
"""

import unittest
from pathlib import Path

from carekind_w8 import adapters, domain, ports
from tests.test_ports_boundaries import imported_modules

ADAPTERS_DIR: Path = Path(adapters.__file__).resolve().parent
STANDARD_LIBRARY_USED: frozenset[str] = frozenset({
	"collections.abc", "contextlib", "dataclasses", "datetime", "hashlib", "json", "pathlib", "sqlite3", "types",
	# 第 07 步 W7 连接模块：importlib 用来按名字导入 W7；os 只用于打开离线模式；sys / threading / time 管理导入、锁和计时
	"importlib", "importlib.util", "os", "sys", "threading", "time",
})
OWN_PACKAGES: tuple[str, ...] = ("carekind_w8.domain", "carekind_w8.ports", "carekind_w8.adapters")


class AdapterBoundaryTest(unittest.TestCase):
	def test_adapters_import_only_standard_library_domain_and_ports(self) -> None:
		for path in sorted(ADAPTERS_DIR.glob("*.py")):
			with self.subTest(file=path.name):
				unexpected = [
					module for module in imported_modules(path)
					if module not in STANDARD_LIBRARY_USED and not module.startswith(OWN_PACKAGES)
				]
				self.assertEqual(unexpected, [])

	def test_domain_and_ports_do_not_import_adapters(self) -> None:
		for package in (domain, ports):
			for path in sorted(Path(package.__file__).resolve().parent.glob("*.py")):
				with self.subTest(file=f"{package.__name__}/{path.name}"):
					self.assertEqual([m for m in imported_modules(path) if m.startswith("carekind_w8.adapters")], [])


if __name__ == "__main__":
	unittest.main()
