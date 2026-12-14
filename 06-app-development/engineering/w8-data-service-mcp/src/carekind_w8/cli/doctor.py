"""W8 环境检查（第 02 步）：确认解释器、依赖、SQLite 和 W7 资源是否就绪，并如实列出尚未验证的部分。

只读检查：不打印密钥或环境变量，不安装依赖，不下载模型，不连接 API，不写数据库或业务数据。
必要项失败时退出码为 1；W7 已知的重建问题只标为警告，不代表全链路已经验证。
在任何目录运行：
	<W8 目录>/.venv/bin/python -m carekind_w8.cli.doctor
"""

import argparse
import importlib
import json
import sqlite3
import subprocess
import sys
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

# 资源位置一律从本文件推算，不依赖终端当前目录。要求以可编辑方式安装（pip install -e .），
# 这样 __file__ 仍指向仓库里的 src/，才能找到同级的 W7 目录。
W8_DIR: Path = Path(__file__).resolve().parents[3]
EXPECTED_VENV: Path = W8_DIR / ".venv"
W7_DIR: Path = W8_DIR.parent / "w7-policy-rag"
DISTRIBUTION: str = "carekind-w8"

# 依赖的发行名 → 导入名；版本要求只从已安装项目的元数据（即 pyproject.toml）读取，不在这里重复写
IMPORT_NAMES: dict[str, str] = {
	"mcp": "mcp",
	"sentence-transformers": "sentence_transformers",
	"transformers": "transformers",
	"torch": "torch",
}
# 后续步骤要用的 MCP 2.x 服务端类（v1 叫 FastMCP，2.x 改名为 MCPServer）
MCP_SERVER_IMPORT: tuple[str, str] = ("mcp.server.mcpserver", "MCPServer")

W7_REQUIRED_FILES: tuple[str, ...] = (
	"rag/retrieve.py",
	"rag/embed.py",
	"rag/build_index.py",
	"rag/embedding_config.v2.json",
	"eval/contract.py",
	"artifacts/index.v2/manifest.json",
	"artifacts/index.v2/chunks.jsonl",
	"artifacts/index.v2/vectors.jsonl",
)
W7_MODULES: tuple[str, ...] = ("rag.retrieve", "eval.contract")

NOT_YET_VERIFIED: tuple[str, ...] = (
	"W7 真实检索：doctor 自己不加载向量模型、不调用 retrieve()；第 07 步的真实检索对照要单独运行 policy_demo compare",
	"W7 离线测试：本步没有重跑（第 01 步记录 rag.test_build_index 有 4 项因文件名问题失败）",
	"W8 MCP server：尚未实现（后续步骤）；第 08 步权限规则、第 09 步三个只读 service 和第 10 步创建 Draft 的 service 由 unittest 验证，doctor 不运行它们",
	"SQLite 数据库文件：doctor 只检查标准库模块可用，不创建也不读取数据库（第 06 步的读写由 tests/adapters/ 验证）",
)

PASS, WARN, FAIL = "通过", "警告", "失败"
SYMBOLS: dict[str, str] = {PASS: "✅", WARN: "⚠️ ", FAIL: "❌"}


@dataclass(frozen=True)
class CheckResult:
	section: str
	name: str
	status: str
	detail: str


def parse_version(text: str) -> tuple[int, ...]:
	return tuple(int(part) for part in text.split(".") if part.isdigit())


def python_in_range(current: tuple[int, ...], requires_python: str) -> bool:
	"""只支持 pyproject.toml 实际用到的 >= 和 < 两种写法，避免为此引入 packaging。"""
	for clause in requires_python.split(","):
		clause = clause.strip()
		if clause.startswith(">=") and current < parse_version(clause[2:]):
			return False
		if clause.startswith("<") and not clause.startswith("<=") and current >= parse_version(clause[1:]):
			return False
	return True


def pinned_requirements() -> dict[str, str]:
	"""从已安装项目的元数据读取 name==version 形式的直接依赖。"""
	pins: dict[str, str] = {}
	for requirement in metadata.requires(DISTRIBUTION) or []:
		name, separator, version = requirement.partition("==")
		if separator:
			pins[name.strip().lower()] = version.strip()
	return pins


def check_interpreter() -> list[CheckResult]:
	section = "Python 解释器"
	current = sys.version_info[:3]
	version_text = ".".join(str(part) for part in current)
	is_w8_venv = sys.prefix != sys.base_prefix and Path(sys.prefix).resolve() == EXPECTED_VENV.resolve()
	venv_detail = "是（W8/.venv）" if is_w8_venv else f"否：当前环境是 {sys.prefix}，应使用 {EXPECTED_VENV}"
	results = [
		CheckResult(section, "实际解释器", PASS, sys.executable),
		CheckResult(section, "运行在 W8 的 .venv", PASS if is_w8_venv else FAIL, venv_detail),
	]
	try:
		requires_python = metadata.metadata(DISTRIBUTION)["Requires-Python"]
	except metadata.PackageNotFoundError:
		results.append(CheckResult(section, "项目安装", FAIL, "没有安装 carekind-w8：在 W8 目录运行 pip install -e ."))
		return results
	in_range = python_in_range(current, requires_python)
	results.append(CheckResult(section, "Python 版本", PASS if in_range else FAIL, f"{version_text}（要求 {requires_python}）"))
	return results


def check_dependency(name: str, expected: str) -> CheckResult:
	section = "本课依赖"
	try:
		installed = metadata.version(name)
	except metadata.PackageNotFoundError:
		return CheckResult(section, name, FAIL, f"未安装（要求 {expected}）")
	if installed != expected:
		return CheckResult(section, name, FAIL, f"已安装 {installed}，要求 {expected}")
	try:
		importlib.import_module(IMPORT_NAMES[name])
	except Exception as error:  # 导入失败的原因各不相同，统一报告类型和信息后继续检查其他项
		return CheckResult(section, name, FAIL, f"{installed}，导入失败：{type(error).__name__}: {error}")
	return CheckResult(section, name, PASS, f"{installed}，导入成功")


def check_dependencies() -> list[CheckResult]:
	try:
		pins = pinned_requirements()
	except metadata.PackageNotFoundError:
		return [CheckResult("本课依赖", "项目元数据", FAIL, "没有安装 carekind-w8，读不到依赖要求")]
	results = [check_dependency(name, pins[name]) for name in IMPORT_NAMES if name in pins]
	missing_pins = [name for name in IMPORT_NAMES if name not in pins]
	if missing_pins:
		results.append(CheckResult("本课依赖", "pyproject 固定版本", FAIL, f"缺少：{', '.join(missing_pins)}"))
	results.append(check_mcp_server_class())
	results.append(check_pip())
	return results


def check_mcp_server_class() -> CheckResult:
	module_name, class_name = MCP_SERVER_IMPORT
	label = f"from {module_name} import {class_name}"
	try:
		getattr(importlib.import_module(module_name), class_name)
	except (ImportError, AttributeError) as error:
		return CheckResult("本课依赖", label, FAIL, f"{type(error).__name__}: {error}")
	return CheckResult("本课依赖", label, PASS, "可以导入（只导入，没有启动服务）")


def check_pip() -> CheckResult:
	"""pip check 只检查已装包之间的依赖声明是否满足，不安装、不联网。"""
	completed = subprocess.run(
		[sys.executable, "-m", "pip", "check"], capture_output=True, text=True, timeout=120, check=False,
	)
	output = (completed.stdout or completed.stderr).strip().splitlines()
	summary = output[0] if output else "（无输出）"
	return CheckResult("本课依赖", "pip check", PASS if completed.returncode == 0 else FAIL, summary)


def check_sqlite() -> list[CheckResult]:
	"""只在内存里执行一条查询，不创建数据库文件。"""
	connection = sqlite3.connect(":memory:")
	try:
		(value,) = connection.execute("SELECT 1").fetchone()
	finally:
		connection.close()
	detail = f"标准库 sqlite3 可用，SQLite {sqlite3.sqlite_version}（内存查询返回 {value}，未创建文件）"
	return [CheckResult("SQLite", "sqlite3", PASS if value == 1 else FAIL, detail)]


def check_w7_files() -> list[CheckResult]:
	section = "W7 资源（只检查文件）"
	if not W7_DIR.is_dir():
		return [CheckResult(section, "W7 目录", FAIL, f"找不到 {W7_DIR}")]
	results = [CheckResult(section, "W7 目录", PASS, str(W7_DIR))]
	for relative in W7_REQUIRED_FILES:
		exists = (W7_DIR / relative).is_file()
		results.append(CheckResult(section, relative, PASS if exists else FAIL, "存在" if exists else "不存在"))
	results.append(check_model_cache())
	return results


def check_model_cache() -> CheckResult:
	"""只查本地缓存里有没有配置固定的模型 commit，不加载模型、不联网。"""
	name = "向量模型本地缓存"
	config_path = W7_DIR / "rag" / "embedding_config.v2.json"
	try:
		config = json.loads(config_path.read_text(encoding="utf-8"))
		from huggingface_hub import try_to_load_from_cache
	except (OSError, ValueError, ImportError) as error:
		return CheckResult("W7 资源（只检查文件）", name, FAIL, f"{type(error).__name__}: {error}")
	cached = try_to_load_from_cache(config["model_id"], "modules.json", revision=config["model_revision"])
	short = config["model_revision"][:8]
	if isinstance(cached, str):
		return CheckResult("W7 资源（只检查文件）", name, PASS, f"{config['model_id']}@{short} 已在缓存（未加载）")
	return CheckResult("W7 资源（只检查文件）", name, FAIL, f"缓存里没有 {config['model_id']}@{short}；本步不下载")


# 在独立子进程里导入 W7 模块：-I 不读环境变量、不把当前目录放进 sys.path；-B 不在 W7 目录写 .pyc。
# 先确认 rag / eval 这两个通用名字没有被其他已安装包占用，再把 W7 目录放到 sys.path 最前面。
W7_IMPORT_PROBE: str = """
import importlib, importlib.util, json, sys
w7_dir, modules = sys.argv[1], sys.argv[2:]
clashes = sorted({m.split(".")[0] for m in modules if importlib.util.find_spec(m.split(".")[0]) is not None})
sys.path.insert(0, w7_dir)
loaded = {m: importlib.import_module(m).__file__ for m in modules}
print(json.dumps({"clashes": clashes, "loaded": loaded}))
"""


def check_w7_imports() -> list[CheckResult]:
	section = "W7 模块导入（只导入，不检索）"
	if not W7_DIR.is_dir():
		return [CheckResult(section, "W7 模块", FAIL, "W7 目录不存在，跳过导入")]
	completed = subprocess.run(
		[sys.executable, "-I", "-B", "-c", W7_IMPORT_PROBE, str(W7_DIR), *W7_MODULES],
		capture_output=True, text=True, timeout=120, check=False,
	)
	if completed.returncode != 0:
		last_line = (completed.stderr.strip().splitlines() or ["（无输出）"])[-1]
		return [CheckResult(section, "W7 模块", FAIL, last_line)]
	report = json.loads(completed.stdout)
	results = [CheckResult(section, "rag / eval 名字冲突", FAIL if report["clashes"] else PASS,
		f"已被其他包占用：{', '.join(report['clashes'])}" if report["clashes"] else "环境里没有同名包")]
	for module, file_path in report["loaded"].items():
		inside = Path(file_path).resolve().is_relative_to(W7_DIR.resolve())
		detail = "来自 W7 目录" if inside else f"来自其他位置：{file_path}"
		results.append(CheckResult(section, module, PASS if inside else FAIL, detail))
	return results


def check_known_w7_issues() -> list[CheckResult]:
	section = "W7 已知问题"
	expected = W7_DIR / "artifacts" / "chunks.v2.jsonl"
	actual = W7_DIR / "artifacts" / "chunks.v2.json"
	if expected.is_file():
		return [CheckResult(section, "chunks.v2.jsonl", PASS, "文件已存在（文件名问题可能已处理，需人工确认）")]
	if actual.is_file():
		detail = ("清单和代码写的是 chunks.v2.jsonl，磁盘上是 chunks.v2.json；重新切块/建索引和 rag.test_build_index "
			"会受影响。现有 index.v2 文件存在，但本步未用它检索。未修复，待老师决定")
		return [CheckResult(section, "chunks.v2.jsonl 文件名不一致", WARN, detail)]
	return [CheckResult(section, "chunks.v2 切块产物", WARN, "chunks.v2.jsonl 和 chunks.v2.json 都不存在")]


def run_all_checks() -> list[CheckResult]:
	return [
		*check_interpreter(),
		*check_dependencies(),
		*check_sqlite(),
		*check_w7_files(),
		*check_w7_imports(),
		*check_known_w7_issues(),
	]


def render(results: list[CheckResult]) -> str:
	lines = ["careKind W8 环境检查（doctor）", f"W8 目录：{W8_DIR}", ""]
	current_section = ""
	for result in results:
		if result.section != current_section:
			current_section = result.section
			lines.append(f"[{current_section}]")
		lines.append(f"  {SYMBOLS[result.status]} {result.status}  {result.name}：{result.detail}")
	lines.extend(["", "[尚未验证（本步没有运行）]", *(f"  ⏸  {item}" for item in NOT_YET_VERIFIED)])
	counts = {status: sum(1 for r in results if r.status == status) for status in (PASS, WARN, FAIL)}
	verdict = "环境未就绪：先处理失败项" if counts[FAIL] else "环境已准备好（不代表 W7 检索或业务功能已经验证）"
	lines.extend(["", f"汇总：通过 {counts[PASS]} · 警告 {counts[WARN]} · 失败 {counts[FAIL]} → {verdict}"])
	return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
	return argparse.ArgumentParser(
		prog="python -m carekind_w8.cli.doctor",
		description=(
			"检查 W8 课程环境：Python 解释器和 .venv、本课依赖的版本与导入、SQLite、W7 资源文件与模块导入、"
			"W7 已知问题，并列出尚未验证的部分。只读：不打印密钥、不安装依赖、不下载模型、不连接 API、不写数据。"
		),
		epilog="退出码：0 = 没有失败项（可能有警告）；1 = 至少一项失败。",
	)


def main(argv: list[str] | None = None) -> int:
	build_parser().parse_args(argv)
	results = run_all_checks()
	print(render(results))
	return 1 if any(result.status == FAIL for result in results) else 0


if __name__ == "__main__":
	sys.exit(main())
