"""第 07 步页面的浏览器检查（Chromium，Playwright）。只读页面，不改任何文件；截图写到给定目录。

需要一个装了 playwright 和 Chromium 的 Python（W8 的 .venv 里没有装，本课不为此加依赖）。
用法（在 W8 目录）：<装了 playwright 的 python> docs/page-build/check7.py <截图目录>
最后一行打印 "problems: none" 表示全部通过。
"""

import json
import sys
from pathlib import Path
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

W8: Path = Path(__file__).resolve().parents[2]
DOCS: Path = W8 / "docs"
PAGE7: Path = DOCS / "7 w7-policy-bridge.html"
README: str = (W8 / "README.md").read_text(encoding="utf-8")
problems: list[str] = []


def need(condition: bool, message: str) -> None:
	if not condition:
		problems.append(message)


def check_links(page: object) -> None:
	hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
	for href in hrefs:
		if href.startswith("#"):
			need(page.query_selector(href) is not None, f"anchor {href}")
		else:
			need((DOCS / unquote(href.split("#")[0])).resolve().exists(), f"link {href}")
	need("6%20storage-adapters.html" in hrefs and "W8_map.html" in hrefs, "prev / map link")


def check_sections(page: object, shots: Path) -> None:
	body = page.inner_text("body")
	for phrase in ("只返回证据片段，不生成回答", "静态快照", "不代表认证或权限策略已经实现", "按钮只复制命令，不会执行", "Safari、Firefox"):
		need(phrase in body, f"missing phrase {phrase}")
	need(page.locator("#word-list .word").count() == 7, "7 words")
	for key in ("fake", "real"):
		page.click(f'.impl-btn[data-impl="{key}"]')
		need(page.locator("#impl-flow .s6-tag.diff").count() == 3, f"diff tags {key}")
		need("visiting@2.0:sec-02:000" in page.text_content("#impl-out"), f"impl out {key}")
	for role, kept, returned in (("family", 3, 3), ("staff", 4, 3)):
		page.click(f'.role-btn[data-role="{role}"]')
		while not page.is_disabled("#walk-prev"):
			page.click("#walk-prev")
		page.click("#walk-next")
		need(page.locator("#walk-rows tr.keep").count() == kept, f"walk keep {role}")
		page.click("#walk-next")
		need(page.is_visible("#walk-vector"), f"vector {role}")
		page.click("#walk-next")
		need(page.locator("#walk-rows tr.top").count() == returned, f"walk top {role}")
		page.click("#walk-next")
		need(page.is_disabled("#walk-next") and page.text_content("#walk-pos") == "第 5 / 5 步", f"walk end {role}")
		page.locator("#walk").screenshot(path=str(shots / f"walk-{role}.png"))
	page.click('.conv-btn[data-role="staff"]')
	need("staff-roster@1.0:sec-01:000" in page.text_content("#conv-w7"), "raw shows hidden chunk")
	need("staff-roster" not in page.text_content("#conv-w8"), "w8 hides chunk")
	need(page.locator("#conv-rows tr").count() == 7, "conv rows")
	buttons = page.locator(".src-btn")
	need(buttons.count() == 3, "source buttons")
	for index in range(buttons.count()):
		buttons.nth(index).click()
		need(page.locator("#source-text mark").count() == 1 and "一字不差" in page.text_content("#source-facts"), f"source {index}")
	buttons.nth(1).click()
	need("至少提前24小时" in page.text_content("#source-text mark"), "hit #2 mark")
	need("DataAccessError" in page.text_content("#mis-fault"), "fault output")


def check_tests_and_demos(page: object) -> None:
	need(page.locator("#cmp-rows tr").count() == 12, "compare rows")
	counts = page.eval_on_selector_all("#test-rows tr td:nth-child(3)", "t=>t.map(x=>+x.textContent)")
	need(sum(counts) == 173, f"test sum {sum(counts)}")
	need("8 处" in page.text_content("#mutation-text"), "mutations")
	commands = page.eval_on_selector_all("#demo-list .cmdline code", "c=>c.map(x=>x.textContent)")
	need(len(commands) == 11, f"cmd count {len(commands)}")
	need(page.locator("#demo-list .s7-does").count() == 10, "every demo command has an explanation")
	need(page.locator("#demo-list .s7-goal").count() == 8, "every demo has a goal")
	need(page.locator("#demo-parts tr").count() == 13, "command parts table")
	need(page.locator("#demo-list .s7-judge").count() == 8, "every demo has a judge box")
	need(page.locator("#demo-list .s7-judge li .means").count() >= 20, "judge items explain meaning")
	need(page.locator("#demo-list .s7-judge .ifnot").count() == 8, "every demo says what a different result means")
	for command in commands:
		need(command in README, f"cmd not in README {command}")
	page.locator("#demo-list .copy").nth(1).click()
	need(page.evaluate("navigator.clipboard.readText()") == commands[1], "clipboard")
	outputs = page.eval_on_selector_all("#demo-list pre", "p=>p.map(x=>x.textContent).join('\\n')")
	for expected in ("原文核对：一致", "模型加载 1 次", "一致 · 最大分数差 0.0e+00", "<W8>/var/policy-compare-02", "【故障】", "OK (skipped=3)"):
		need(expected in outputs, f"demo output {expected}")
	for list_id, minimum in (("done-list", 5), ("unverified-list", 3), ("limit-list", 5), ("later-list", 3)):
		need(page.locator(f"#{list_id} li").count() >= minimum, list_id)


def check_filemap(page: object) -> None:
	spec = json.loads(page.text_content("#filemap-spec"))
	nodes = [node for column in spec["columns"] for group in column["groups"] for node in group["nodes"]]
	need(page.locator(".fm-node").count() == len(nodes), "fm nodes")
	for node in nodes:
		if node.get("run"):
			need(node["run"] in README, f"fm run {node['run']}")
	for index, route in enumerate(spec["routes"]):
		page.locator(".fm-bar button").nth(index).click()
		want = 0 if "order" not in route else len(nodes) - len(set(route["order"]))
		need(page.locator(".fm-node.fm-dim").count() == want, f"route {route['label']}")
	page.locator(".fm-bar button").nth(0).click()
	for index, node in enumerate(nodes):
		page.locator(".fm-node").nth(index).click()
		need(page.text_content(".fm-info h4") == (node.get("path") or node["name"]), f"fm info {node['key']}")
		for href in page.eval_on_selector_all(".fm-info a", "a=>a.map(x=>x.getAttribute('href'))"):
			need((DOCS / unquote(href)).resolve().exists(), f"fm href {href}")


def check_widths(page: object, shots: Path) -> None:
	for width in (1920, 1280, 1024, 375):
		page.set_viewport_size({"width": width, "height": 900})
		overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
		need(overflow <= 0, f"overflow {overflow} at {width}")
		narrow = page.eval_on_selector_all("td, .s6-impl, .fm-node, .word",
			"a=>a.filter(x=>{const r=x.getBoundingClientRect();return r.width>0&&r.width<100&&x.textContent.trim().length>8}).map(x=>x.textContent.slice(0,20))")
		need(not narrow, f"narrow at {width}: {narrow[:5]}")
		font = page.eval_on_selector_all("main *",
			"a=>Math.min(...a.filter(x=>x.offsetParent!==null&&[...x.childNodes].some(c=>c.nodeType===3&&c.textContent.trim())).map(x=>parseFloat(getComputedStyle(x).fontSize)))")
		need(font >= 14, f"font {font} at {width}")
		page.screenshot(path=str(shots / f"full-{width}.png"), full_page=True)


def main() -> int:
	shots = Path(sys.argv[1])
	shots.mkdir(parents=True, exist_ok=True)
	with sync_playwright() as playwright:
		browser = playwright.chromium.launch()
		context = browser.new_context(viewport={"width": 1280, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
		page = context.new_page()
		external: list[str] = []
		errors: list[str] = []
		page.on("request", lambda request: external.append(request.url) if not request.url.startswith(("file://", "data:")) else None)
		page.on("console", lambda message: errors.append(f"{message.type}: {message.text}") if message.type in ("error", "warning") else None)
		page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
		page.goto(PAGE7.as_uri())
		page.wait_for_load_state("load")
		need("/Users/" not in page.content(), "personal path")
		check_links(page)
		check_sections(page, shots)
		check_tests_and_demos(page)
		check_filemap(page)
		check_widths(page, shots)
		need(not external, f"external {external}")
		need(not errors, f"errors {errors}")
		browser.close()
	print("problems:", problems or "none")
	return 1 if problems else 0


if __name__ == "__main__":
	sys.exit(main())
