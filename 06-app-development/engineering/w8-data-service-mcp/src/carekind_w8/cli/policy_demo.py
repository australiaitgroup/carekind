"""W8 第 07 步课堂演示：经 W7 连接模块做真实政策检索。每个子命令单独运行。

	search    用指定角色查一次，看到真实片段、排名、分数和出处（含原文核对）
	repeat    同一个连接实例连续查询几次，看索引和模型只加载一次
	compare   先直接调用 W7 原始入口，再经 W8 连接模块，比较结果，写进 --run-dir（W8 的 var/ 下）
	fault     在 --run-dir 里复制一份索引并改坏一个向量，看到 DataAccessError，而不是空结果

--role 是教学输入，代表"可信上层已经算好的角色"；第 07 步没有实现认证或权限策略（第 08 步）。
只返回证据片段，不生成回答，不调用生成式模型。模型只从本机缓存加载（离线模式），不下载。
输出标签：【实际检索结果】真实模型 + 真实索引；【未验证】原文没有声明生效日期；【故障】依赖出错。
在 W8 目录运行：.venv/bin/python -m carekind_w8.cli.policy_demo <子命令> …
"""

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

from carekind_w8.adapters.w7_loader import W7_DIR, load_w7_modules
from carekind_w8.adapters.w7_policy import W7PolicySearch, require_offline_mode
from carekind_w8.cli.policy_compare import run_comparison
from carekind_w8.domain.models import PolicyHit, PolicySearchResult, SearchPolicyInput
from carekind_w8.ports.records import DataAccessError

DEFAULT_QUESTION: str = "家属探访需要提前多久预约？"
ROLES: tuple[str, ...] = ("family", "staff")
ROLE_NOTE: str = "角色由命令参数指定，是教学输入，不代表认证或权限策略已经实现"
COMPARE_FILE: str = "compare.json"


def source_check(hit: PolicyHit) -> str:
	"""按出处打开 W7 原文，取 [start_char, end_char) 与片段正文比较：老师可以照同样的方法手工核对。"""
	original = (W7_DIR / hit.source.path).read_text(encoding="utf-8")
	excerpt = original[hit.source.start_char:hit.source.end_char]
	return "一致" if excerpt == hit.text else "不一致（请检查索引是否与原文同步）"


def print_hit(hit: PolicyHit) -> None:
	source = hit.source
	date_status = (f"{hit.effective_date.isoformat()}（已声明）" if hit.effective_date_verified
		else "【未验证】原文没有声明 effective_date")
	print(f"  #{hit.rank}  relevance_score={hit.relevance_score:.4f}  {source.chunk_id}")
	print(f"      出处：{source.document_id} v{source.document_version} · {source.section_id}「{source.section_title}」")
	print(f"      原文：<W7>/{source.path} 第 {source.start_char}–{source.end_char} 字符 · 原文核对：{source_check(hit)}")
	print(f"      生效日期：{date_status}")
	print(f"      正文：{hit.text}")


def print_result(result: PolicySearchResult, question: str) -> None:
	print(f"【实际检索结果】问题：{question}")
	print(f"  policy_role={result.policy_role} · as_of={result.as_of.isoformat()} · top_k={result.top_k}（{ROLE_NOTE}）")
	print(f"  索引：{result.index.index_path} · manifest_sha256={result.index.manifest_sha256[:16]}…")
	print(f"  模型：{result.index.model_id}@{result.index.model_revision[:12]}")
	if not result.hits:
		print(f"  空结果（正常结果，不是故障）：{result.no_match_reason}")
	for hit in result.hits:
		print_hit(hit)
	for note in result.unverified:
		print(f"  【未验证】{note}")
	print(f"  说明：{result.relevance_note}")


def print_stats(search: W7PolicySearch) -> None:
	stats = search.stats
	prepare = "未加载" if stats.model_prepare_seconds is None else f"{stats.model_prepare_seconds:.2f} 秒"
	print(f"  连接实例：索引加载 {stats.index_loads} 次 · 模型加载 {stats.model_loads} 次（准备耗时 {prepare}）"
		f" · 已查询 {stats.queries} 次 · 本次查询 {stats.last_query_seconds:.4f} 秒")


def command_search(arguments: argparse.Namespace) -> int:
	search = W7PolicySearch()
	query = SearchPolicyInput(arguments.question, arguments.as_of, arguments.top_k)
	print_result(search.search(query, arguments.role), arguments.question)
	print_stats(search)
	return 0


def command_repeat(arguments: argparse.Namespace) -> int:
	search = W7PolicySearch()
	query = SearchPolicyInput(arguments.question, arguments.as_of, arguments.top_k)
	print(f"同一个连接实例连续查询 {arguments.times} 次（角色轮流 {' / '.join(ROLES)}；{ROLE_NOTE}）")
	for number in range(1, arguments.times + 1):
		role = ROLES[(number - 1) % len(ROLES)]
		result = search.search(query, role)
		top = result.hits[0].source.chunk_id if result.hits else "（空结果）"
		print(f"\n第 {number} 次 · {role} · 第 1 名 {top}")
		print_stats(search)
	print("\n第 1 次查询包含导入 torch、加载模型和读取索引；之后复用同一份索引和模型。耗时随机器变化，不代表固定加速比例。")
	return 0


def prepare_run_dir(run_dir: Path) -> bool:
	"""运行证据只写进 W8 的运行目录：拒绝 W7 里的目录，也拒绝已有文件的目录。"""
	if run_dir.resolve().is_relative_to(W7_DIR.resolve()):
		print(f"运行目录不能在 W7 里：{run_dir}（W7 只读）")
		return False
	if run_dir.exists() and any(run_dir.iterdir()):
		print(f"运行目录已有文件，停止以免覆盖：{run_dir}（重复演示请换一个新目录）")
		return False
	run_dir.mkdir(parents=True, exist_ok=True)
	return True


def command_compare(arguments: argparse.Namespace) -> int:
	if not prepare_run_dir(arguments.run_dir):
		return 2
	query = SearchPolicyInput(arguments.question, arguments.as_of, arguments.top_k)
	report = run_comparison(load_w7_modules(), query, ROLES) | {"working_directory": str(Path.cwd())}
	with (arguments.run_dir / COMPARE_FILE).open("x", encoding="utf-8") as file:
		file.write(json.dumps(report, ensure_ascii=False, indent="\t") + "\n")
	print(f"【实际检索结果】W7 原始入口 vs W8 连接模块（问题：{query.question}，as_of={query.as_of}，top_k={query.top_k}）")
	print(f"  索引 manifest_sha256={report['index']['manifest_sha256'][:16]}… · 模型 {report['index']['model_id']}")
	for item in report["comparisons"]:
		order = " > ".join(row["chunk_id"] for row in item["w8_bridge"]["hits"])
		print(f"  {item['policy_role']:<6} {item['verdict']} · 最大分数差 {item['max_score_difference']:.1e} · 顺序 {order}")
		for difference in item["differences"]:
			print(f"         差异：{difference}")
	print(f"  完整记录：{arguments.run_dir / COMPARE_FILE}")
	return 0 if report["all_consistent"] else 1


def command_fault(arguments: argparse.Namespace) -> int:
	if not prepare_run_dir(arguments.run_dir):
		return 2
	broken = arguments.run_dir / "broken-index"
	shutil.copytree(load_w7_modules().default_index_dir, broken, ignore=shutil.ignore_patterns("*.md"))
	vectors = broken / "vectors.jsonl"
	vectors.write_text(vectors.read_text(encoding="utf-8").replace("0.0", "0.1", 1), encoding="utf-8")
	print(f"已复制索引到 {broken}，并改动 vectors.jsonl 里的一个数字（W7 原索引没有改动）")
	try:
		W7PolicySearch(index_dir=broken).search(SearchPolicyInput(DEFAULT_QUESTION, arguments.as_of, 3), "family")
	except DataAccessError as error:
		print(f"【故障】DataAccessError：{error}")
		print("  这是故障，不是\"没有匹配\"：连接模块没有返回空结果，后续 service 会把它转成 DEPENDENCY_UNAVAILABLE")
		return 0
	print("没有报错：这不符合预期，请检查")
	return 1


def build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="W8 第 07 步：经 W7 连接模块做真实政策检索")
	commands = parser.add_subparsers(dest="command", required=True)
	for name, handler in (("search", command_search), ("repeat", command_repeat), ("compare", command_compare),
			("fault", command_fault)):
		command = commands.add_parser(name)
		command.set_defaults(handler=handler)
		command.add_argument("--as-of", type=date.fromisoformat, default=date.today(), help="检索日期 YYYY-MM-DD，默认今天")
		if name in ("search", "repeat", "compare"):
			command.add_argument("--question", default=DEFAULT_QUESTION)
			command.add_argument("--top-k", type=int, default=3)
		if name == "search":
			command.add_argument("--role", required=True, choices=ROLES, help=ROLE_NOTE)
		if name == "repeat":
			command.add_argument("--times", type=int, default=3)
		if name in ("compare", "fault"):
			command.add_argument("--run-dir", type=Path, required=True, help="W8 的运行目录，例如 var/policy-compare-01")
	return parser


def main(argv: list[str] | None = None) -> int:
	arguments = build_parser().parse_args(argv)
	# 必须在任何代码导入 huggingface_hub 之前打开离线模式
	require_offline_mode()
	try:
		return arguments.handler(arguments)
	except DataAccessError as error:
		print(f"【故障】DataAccessError：{error}（如果是模型缺失：本步不自动下载，请先确认本机缓存）")
		return 1


if __name__ == "__main__":
	sys.exit(main())
