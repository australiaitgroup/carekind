"""W8 第 07 步：找到同级的 W7 目录，并安全地导入 W7 的检索模块。整个 W8 只有这个文件管理 W7 导入。

W7 的 rag/、eval/ 目录没有 __init__.py，模块之间用 `from rag.embed import …`、`from eval.contract import …`
互相导入，所以必须把 W7 目录放进 sys.path。rag、eval 是很通用的名字，容易和别的包撞名，因此：
1. W7 目录从本文件的 __file__ 推算，不看终端当前目录；
2. 导入前用 importlib.util.find_spec 确认环境里没有别的 rag / eval；已经在 sys.modules 里的，必须来自 W7；
3. 导入时临时打开 sys.dont_write_bytecode，不在 W7 目录写 .pyc；导入后核对所有 rag.* / eval.* 模块都来自 W7；
4. 同一进程第二次调用直接复用第一次导入的模块（重新核对来源），不会把自己导入的 W7 当成外部冲突。
本文件只导入 W7 的 Python 代码，不读索引、不加载向量模型（torch 等在第一次真正检索时才导入）。
"""

import importlib
import importlib.util
import sys
import threading
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

from carekind_w8.ports.records import DataAccessError

# src/carekind_w8/adapters/w7_loader.py → parents[3] 是 W8 目录；W7 是它的同级目录
W8_DIR: Path = Path(__file__).resolve().parents[3]
W7_DIR: Path = W8_DIR.parent / "w7-policy-rag"
W7_TOP_LEVEL: tuple[str, ...] = ("rag", "eval")
W7_ENTRY_MODULE: str = "rag.retrieve"
IMPORT_OPERATION: str = "导入 W7 检索模块"


@dataclass(frozen=True)
class W7Modules:
	"""连接模块需要的 W7 对象；全部来自 W7 自己的代码，W8 不复制。"""

	w7_dir: Path
	retrieve_module: ModuleType
	embed_module: ModuleType

	@property
	def default_index_dir(self) -> Path:
		return self.w7_dir / "artifacts" / "index.v2"

	@property
	def default_config_path(self) -> Path:
		return self.embed_module.DEFAULT_EMBEDDING_CONFIG


_lock: threading.Lock = threading.Lock()
_loaded: dict[Path, W7Modules] = {}


def is_inside(path_text: str | None, directory: Path) -> bool:
	return path_text is not None and Path(path_text).resolve().is_relative_to(directory)


def module_locations(module: ModuleType) -> list[str]:
	"""普通模块看 __file__；W7 的 rag / eval 是命名空间包，没有 __file__，要看 __path__ 里的每一个目录。"""
	if getattr(module, "__file__", None):
		return [module.__file__]
	return [str(entry) for entry in getattr(module, "__path__", [])]


def w7_module_names() -> list[str]:
	return sorted(name for name in sys.modules if name.split(".")[0] in W7_TOP_LEVEL)


def check_loaded_modules_come_from(w7_dir: Path, names: Iterable[str]) -> None:
	for name in names:
		locations = module_locations(sys.modules[name])
		if not locations or not all(is_inside(location, w7_dir) for location in locations):
			raise DataAccessError(IMPORT_OPERATION, f"模块 {name} 不是来自 W7 目录（同名模块冲突）")


def check_no_foreign_packages(w7_dir: Path) -> None:
	"""导入前：sys.modules 里已有的 rag / eval 必须来自 W7；还没导入的，在 sys.path 里只能找到 W7 的那一份。"""
	check_loaded_modules_come_from(w7_dir, w7_module_names())
	for name in W7_TOP_LEVEL:
		if name in sys.modules:
			continue
		spec = importlib.util.find_spec(name)
		if spec is None:
			continue
		locations = [spec.origin] if spec.origin not in (None, "namespace") else list(spec.submodule_search_locations or [])
		if not all(is_inside(location, w7_dir) for location in locations):
			raise DataAccessError(IMPORT_OPERATION, f"环境里已有别的 {name} 包（同名模块冲突）")


def import_w7(w7_dir: Path) -> W7Modules:
	if not (w7_dir / "rag" / "retrieve.py").is_file():
		raise DataAccessError(IMPORT_OPERATION, "找不到 W7 目录或 rag/retrieve.py")
	check_no_foreign_packages(w7_dir)
	if str(w7_dir) not in sys.path:
		sys.path.insert(0, str(w7_dir))
	previous = sys.dont_write_bytecode
	sys.dont_write_bytecode = True
	try:
		retrieve_module = importlib.import_module(W7_ENTRY_MODULE)
		embed_module = importlib.import_module("rag.embed")
	except ImportError as error:
		raise DataAccessError(IMPORT_OPERATION, "W7 模块导入失败") from error
	finally:
		sys.dont_write_bytecode = previous
	check_loaded_modules_come_from(w7_dir, w7_module_names())
	return W7Modules(w7_dir, retrieve_module, embed_module)


def load_w7_modules(w7_dir: Path = W7_DIR) -> W7Modules:
	"""返回 W7 的检索模块。第一次调用时导入；之后复用同一批模块，但每次都重新核对它们仍然来自 W7。"""
	resolved = w7_dir.resolve()
	with _lock:
		cached = _loaded.get(resolved)
		if cached is not None and sys.modules.get(W7_ENTRY_MODULE) is cached.retrieve_module:
			check_loaded_modules_come_from(resolved, w7_module_names())
			return cached
		modules = import_w7(resolved)
		_loaded[resolved] = modules
		return modules
