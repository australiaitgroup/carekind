"""把 explain_data.py 的命令解释注入第 02–06 步网页（可重复运行）。

用法（在 W8 目录）：.venv/bin/python -B docs/page-build/explain_commands.py
每个页面末尾放一段由标记包住的样式、JSON 数据和脚本；再次运行先删掉旧的一段再放新的，页面其他部分不动。
脚本在浏览器里找到"运行命令"区域的每一行命令，在命令下面插入"目的 / 做什么 / 怎样判断"，
并隐藏被它取代的旧提示（第 02 步的"正常结果 / 失败时"、第 03 步的灰字、第 06 步的一句话"怎样判断成功"）。
只用 textContent 写入，不引入外部资源。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from explain_data import PAGES  # noqa: E402

DOCS: Path = Path(__file__).resolve().parents[1]
README: str = (DOCS.parent / "README.md").read_text(encoding="utf-8")
START: str = "<!-- cmd-explain:start（由 docs/page-build/explain_commands.py 生成，不要手改） -->"
END: str = "<!-- cmd-explain:end -->"

STYLE: str = """<style>
	.cx-goal, .cx-does { margin: 4px 0 8px; overflow-wrap: anywhere; }
	.cx-does { padding: 6px 10px; border-left: 4px solid #9aa7e0; background: #f6f7fd; border-radius: 4px; }
	.cx-judge { margin: 6px 0 12px; padding: 8px 12px; background: #eaf6ee; border: 1px solid #9cc9a9; border-radius: 8px; color: #17442a; overflow-wrap: anywhere; }
	.cx-judge ol { margin: 6px 0 4px; padding-left: 1.5em; }
	.cx-judge li { margin: 6px 0; }
	.cx-judge .see { display: block; font-weight: 600; }
	.cx-judge .means { display: block; color: #1d2a24; }
	.cx-judge .ifnot { margin: 6px 0 0; padding-top: 6px; border-top: 1px dashed #9cc9a9; }
</style>"""

SCRIPT: str = """<script>
(function () {
	"use strict";
	const DATA = JSON.parse(document.getElementById("cmd-explain-data").textContent);
	function node(tag, cls, children) {
		const item = document.createElement(tag);
		if (cls) item.className = cls;
		for (const child of children || []) item.append(child);
		return item;
	}
	function labelled(cls, label, text) {
		const strong = node("strong", "", []);
		strong.textContent = label;
		return node("p", cls, [strong, document.createTextNode(text)]);
	}
	function line(cls, text) { const item = node("span", cls, []); item.textContent = text; return item; }
	function judge(entry) {
		const title = node("strong", "", []);
		title.textContent = "怎样判断（逐条对照输出）";
		const list = node("ol", "", entry.checks.map(([see, means]) =>
			node("li", "", [line("see", "应该看到：" + see), line("means", "说明：" + means)])));
		const ifNot = node("p", "ifnot", []);
		ifNot.textContent = "如果不一样：" + entry.if_not;
		return node("div", "cx-judge", [title, list, ifNot]);
	}
	for (const scope of document.querySelectorAll(DATA.scope)) {
		for (const cmdline of scope.querySelectorAll(".cmdline")) {
			const entry = DATA.cmds[cmdline.querySelector("code").textContent.trim()];
			if (!entry) { cmdline.dataset.cxMissing = "1"; continue; }
			const parts = [];
			if (entry.goal) parts.push(labelled("cx-goal", "目的：", entry.goal));
			parts.push(labelled("cx-does", "这条命令做什么：", entry.does));
			if (entry.checks) parts.push(judge(entry));
			cmdline.after(...parts);
			const step = cmdline.closest("li");
			if (step) step.querySelectorAll(":scope > dl, :scope > p.muted").forEach((old) => { old.style.display = "none"; });
		}
		for (const box of scope.querySelectorAll(".s6-demo")) {
			const demo = (DATA.demos || {})[box.querySelector("h3").textContent.trim()];
			if (demo) {
				box.querySelector("h3").after(labelled("cx-goal", "这个演示要说明：", demo.goal));
				box.append(judge(demo));
			}
			if (box.querySelector(".cx-judge")) box.querySelectorAll(".s6-ok").forEach((old) => { old.style.display = "none"; });
		}
	}
})();
</script>"""


def check_data(page: dict) -> None:
	"""命令必须和 W8 README 一致，每条都要有"做什么"；带判断的条目要有"如果不一样"。"""
	for command, entry in page["cmds"].items():
		assert command in README, f"不在 README：{command}"
		assert entry["does"], command
		assert "checks" not in entry or entry["if_not"], command
	for title, demo in page.get("demos", {}).items():
		assert demo["goal"] and demo["checks"] and demo["if_not"], title


def block(page: dict) -> str:
	data = json.dumps(page, ensure_ascii=False).replace("<", "\\u003c")
	return "\n".join([START, STYLE, f'<script type="application/json" id="cmd-explain-data">{data}</script>', SCRIPT, END])


def inject(path: Path, page: dict) -> None:
	html = path.read_text(encoding="utf-8")
	html = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n", "", html, flags=re.S)
	assert html.count("</body>") == 1, path.name
	path.write_text(html.replace("</body>", block(page) + "\n</body>"), encoding="utf-8")


def main() -> int:
	for name, page in PAGES.items():
		check_data(page)
		inject(DOCS / name, page)
		print(f"{name}：{len(page['cmds'])} 条命令，{len(page.get('demos', {}))} 个演示")
	return 0


if __name__ == "__main__":
	sys.exit(main())
