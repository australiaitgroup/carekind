"""把一次评测的 traces 汇总成 summary.json 和给人看的 report.md。

只统计自动检查和调用错误；人工评分标为待评，整体是否通过在门槛确认前不判定。
"""

from checks import CHECK_NAMES, CHECK_STATUSES

HUMAN_SCORE_PENDING: str = "待评"
OVERALL_UNDECIDED: str = "未判定：人工评分待评，整体通过门槛待确认（见 eval/acceptance.md），不宣布整轮通过"
STATUS_LABELS: dict[str, str] = {
	"pass": "通过",
	"fail": "**失败**",
	"not_applicable": "不适用",
	"unverified": "未验证",
}
ANSWER_PREVIEW_CHARS: int = 80


def summarize(run_id: str, traces: list[dict]) -> dict:
	counts = {name: {status: 0 for status in CHECK_STATUSES} for name in CHECK_NAMES}
	for trace in traces:
		for check in trace["checks"] or []:
			counts[check["name"]][check["status"]] += 1
	return {
		"run_id": run_id,
		"case_count": len(traces),
		"checked_cases": sum(trace["checks"] is not None for trace in traces),
		# 调用错误单独计数：这些题没有输出，也没有跑检查，不能算成拒答或通过
		"call_errors": sum(trace["error"] is not None for trace in traces),
		"checks": counts,
		"human_scoring": f"{HUMAN_SCORE_PENDING}（0/{len(traces)} 已评）",
		"overall": OVERALL_UNDECIDED,
	}


def _cell(text: str) -> str:
	# Markdown 表格单元格里不能有换行和竖线
	flat = text.replace("\n", " ").replace("|", "\\|")
	return flat if len(flat) <= ANSWER_PREVIEW_CHARS else flat[:ANSWER_PREVIEW_CHARS] + "…"


def _actual_behavior(trace: dict) -> str:
	if trace["error"] is not None:
		return "调用错误"
	return "拒答" if trace["output"]["no_answer"] else "作答"


def _summary_section(summary: dict) -> list[str]:
	lines = ["## 自动检查汇总", "", "| 检查项 | 通过 | 失败 | 不适用 | 未验证 |", "|---|---|---|---|---|"]
	for name, counts in summary["checks"].items():
		lines.append(f"| {name} | " + " | ".join(str(counts[status]) for status in CHECK_STATUSES) + " |")
	lines += ["", f"- 调用错误：{summary['call_errors']} 题（没有输出，未做检查，单独统计）", ""]
	return lines


def _case_table(traces: list[dict]) -> list[str]:
	header = "| 题号 | 类别 | 预期 | 实际 | " + " | ".join(CHECK_NAMES) + " | 耗时 (ms) | 人工评分 |"
	lines = ["## 逐题结果", "", header, "|" + "---|" * (len(CHECK_NAMES) + 6)]
	for trace in traces:
		checks = {check["name"]: STATUS_LABELS[check["status"]] for check in trace["checks"] or []}
		statuses = " | ".join(checks.get(name, "—") for name in CHECK_NAMES)
		lines.append(
			f"| {trace['case_id']} | {trace['category']} | {trace['expected']['expected_behavior']} | "
			f"{_actual_behavior(trace)} | {statuses} | {trace['duration_ms']} | {trace['human_score']} |"
		)
	return lines + [""]


def _case_details(traces: list[dict]) -> list[str]:
	lines = ["## 每题关键原因", ""]
	for trace in traces:
		qa_input = trace["input"]
		lines += [f"### {trace['case_id']}", "", f"- 问题：{qa_input['question']}（role: {qa_input['role']}）"]
		if trace["error"] is not None:
			lines += [f"- 调用错误：{trace['error']['type']}：{_cell(trace['error']['message'])}", ""]
			continue
		lines.append(f"- 回答：{_cell(trace['output']['answer'])}")
		for check in trace["checks"]:
			lines.append(f"- {check['name']}：{STATUS_LABELS[check['status']]}，{check['reason']}")
		lines.append("")
	return lines


def render_report(manifest: dict, summary: dict, traces: list[dict]) -> str:
	header = [
		f"# 评测报告 {manifest['run_id']}",
		"",
		f"- 时间：{manifest['created_at']}",
		f"- 候选：{manifest['candidate']} · 模型：{manifest['model']}",
		f"- 题库：`{manifest['dataset']['path']}`（共 {manifest['dataset']['total_cases']} 题，本次 {len(traces)} 题："
		f"{', '.join(manifest['selected_case_ids'])}）",
		"",
		f"> 人工评分：{summary['human_scoring']}。整体结果：{summary['overall']}。",
		"> 自动检查只说明格式、来源可核对、拒答、检索和权限；回答是否被原文支持由人工按 `eval/rubric.md` 评分。",
		"",
	]
	return "\n".join(header + _summary_section(summary) + _case_table(traces) + _case_details(traces))
