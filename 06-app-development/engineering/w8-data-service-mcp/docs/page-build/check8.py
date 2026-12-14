"""第 08 步页面的浏览器检查（Chromium，Playwright）。只读页面，不改任何文件；截图写到给定目录。

需要一个装了 playwright 和 Chromium 的 Python（W8 的 .venv 里没有装，本课不为此加依赖）。
用法（在 W8 目录）：<装了 playwright 的 python> -B docs/page-build/check8.py <截图目录>
最后一行打印 "problems: none" 表示全部通过。宽度、字号、文件图的检查与 check7.py 相同。
"""

import sys
from pathlib import Path
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check7  # noqa: E402

W8: Path = Path(__file__).resolve().parents[2]
DOCS: Path = W8 / "docs"
PAGE8: Path = DOCS / "8 permission-matrix.html"
README: str = (W8 / "README.md").read_text(encoding="utf-8")
problems: list[str] = check7.problems
need = check7.need


def check_links(page: object) -> None:
	hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
	for href in hrefs:
		if href.startswith("#"):
			need(page.query_selector(href) is not None, f"anchor {href}")
		else:
			need((DOCS / unquote(href.split("#")[0])).resolve().exists(), f"link {href}")
	need("7%20w7-policy-bridge.html" in hrefs and "W8_map.html" in hrefs, "prev / map link")


def check_sections(page: object, shots: Path) -> None:
	body = page.inner_text("body")
	for phrase in ("不代表已经实现登录认证或生产身份系统", "静态快照", "还没有实现", "按钮只复制命令，不会执行", "Safari、Firefox",
			"没有用真实向量检索代替权限测试", "没有解决生产环境的实时并发问题"):
		need(phrase in body, f"missing phrase {phrase}")
	need("已成功执行" not in body, "must not claim business success")
	need(page.locator("#word-list .word").count() == 6, "6 words")
	need(page.locator("#flow-chain .box").count() == 7 and page.locator("#flow-chain .box.computed").count() == 1, "flow chain")
	need("SCOPE_STAFF_A1" in page.text_content("#flow-before"), "handwritten scope shown")
	expected = {"STAFF-A1": "['RES-A01', 'RES-A02']", "STAFF-A2": "['RES-A03']", "STAFF-B1": "['RES-B01']", "FAMILY-A01": "没有 AccessScope"}
	for key, text in expected.items():
		page.click(f'.scope-btn[data-key="{key}"]')
		need(page.get_attribute(f'.scope-btn[data-key="{key}"]', "aria-pressed") == "true", f"pressed {key}")
		need(text in page.text_content("#scope-result"), f"scope result {key}")
		need(f'"{key}"' in page.text_content("#scope-principal"), f"principal json {key}")
	page.click('.scope-btn[data-key="STAFF-A1"]')
	need("同机构 ≠ 被分配" in page.text_content("#scope-steps"), "a1 others step")
	page.locator("#scope").screenshot(path=str(shots / "scope-a1.png"))
	need(page.locator("#matrix-rows tr").count() == 4 and page.locator("#layer-rows tr").count() == 4, "matrix tables")
	line = lambda selector: next(x for x in page.text_content(selector).splitlines() if "对外错误" in x)  # noqa: E731
	need(line("#out-a03") == line("#out-a99"), "a03 == a99 public")
	need(page.locator("#state-rows tr").count() == 3, "state rows")
	need(page.locator("#outcome-rows tr").count() == 3 and page.locator("#fail-rows tr").count() == 2, "audit tables")
	need("原操作结果 RESOURCE_UNAVAILABLE" in page.text_content("#out-fault-denied"), "fault denied output")


def check_tests_and_demos(page: object) -> None:
	counts = page.eval_on_selector_all("#test-rows tr td:nth-child(3)", "t=>t.map(x=>+x.textContent)")
	need(sum(counts) == 60 and len(counts) == 5, f"test sum {sum(counts)}")
	commands = page.eval_on_selector_all("#demo-list .cmdline code", "c=>c.map(x=>x.textContent)")
	need(len(commands) == 16, f"cmd count {len(commands)}")
	need(page.locator("#demo-list .s8-does").count() == 15, "every demo command has an explanation")
	need(page.locator("#demo-list .s8-goal").count() == 10, "every demo has a goal")
	need(page.locator("#demo-list .s8-judge").count() == 10, "every demo has a judge box")
	need(page.locator("#demo-list .s8-judge .ifnot").count() == 10, "every demo has if-not")
	need(page.locator("#demo-parts tr").count() == 7, "command parts table")
	for command in commands:
		need(command in README, f"cmd not in README {command}")
	page.locator("#demo-list .copy").nth(2).click()
	need(page.evaluate("navigator.clipboard.readText()") == commands[2], "clipboard")
	outputs = page.eval_on_selector_all("#demo-list pre", "p=>p.map(x=>x.textContent).join('\\n')")
	for text in ("outcome=allowed", "ACCESS_DENIED", "policy_role=family", "读回审计表：0 行", "VERSION_CONFLICT",
			"身份无法建立", "<W8>/var/access-demo-01/access-audit.sqlite3", "OK (skipped=3)"):
		need(text in outputs, f"demo output {text}")
	for list_id in ("done-list", "later9-list", "later10-list", "limit-list"):
		need(page.locator(f"#{list_id} li").count() >= 3, list_id)


def main() -> int:
	shots = Path(sys.argv[1])
	shots.mkdir(parents=True, exist_ok=True)
	check7.README = README
	with sync_playwright() as playwright:
		browser = playwright.chromium.launch()
		context = browser.new_context(viewport={"width": 1280, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
		page = context.new_page()
		external: list[str] = []
		errors: list[str] = []
		page.on("request", lambda request: external.append(request.url) if not request.url.startswith(("file://", "data:")) else None)
		page.on("console", lambda message: errors.append(f"{message.type}: {message.text}") if message.type in ("error", "warning") else None)
		page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
		page.goto(PAGE8.as_uri())
		page.wait_for_load_state("load")
		need("/Users/" not in page.content(), "personal path")
		check_links(page)
		check_sections(page, shots)
		check_tests_and_demos(page)
		check7.check_filemap(page)
		check7.check_widths(page, shots)
		need(not external, f"external {external}")
		need(not errors, f"errors {errors}")
		browser.close()
	print("problems:", problems or "none")
	return 1 if problems else 0


if __name__ == "__main__":
	sys.exit(main())
