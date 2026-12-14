"""第 10 步页面的浏览器检查（Chromium，Playwright）。只读页面，不改任何文件；截图写到给定目录。

需要一个装了 playwright 和 Chromium 的 Python（W8 的 .venv 里没有装，本课不为此加依赖）。
用法（在 W8 目录）：<装了 playwright 的 python> -B docs/page-build/check10.py <截图目录>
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
PAGE10: Path = DOCS / "10 create-draft-service.html"
README: str = (W8 / "README.md").read_text(encoding="utf-8")
problems: list[str] = check7.problems
need = check7.need
CASE_OUTPUT: dict[str, str] = {"首次创建": "is_replay=False", "重放": "is_replay=True", "冲突": "IDEMPOTENCY_CONFLICT"}


def check_links(page: object) -> None:
	hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
	for href in hrefs:
		if href.startswith("#"):
			need(page.query_selector(href) is not None, f"anchor {href}")
		else:
			need((DOCS / unquote(href.split("#")[0])).resolve().exists(), f"link {href}")
	need("9%20read-services.html" in hrefs and "W8_map.html" in hrefs, "prev / map link")


def check_sections(page: object, shots: Path) -> None:
	body = page.inner_text("body")
	for phrase in ("只创建待人工审核的草稿", "静态快照", "没有接 MCP", "不是登录", "不调用任何模型", "按钮只复制命令，不会执行",
			"Safari、Firefox", "不代表解决了生产环境里转录被实时修改时的并发问题", "不是新的业务接口"):
		need(phrase in body, f"missing phrase {phrase}")
	need(page.locator("#word-list .word").count() == 6, "6 words")
	need(page.locator("#flow-chain .stage").count() == 7, "7 chain stages")
	need(page.locator("#split-rows tr").count() == 6, "split table")
	need(page.locator("#key-rows tr").count() == 3 and page.locator("#key-values div").count() == 3, "key table / values")
	need(page.locator("#case-rows tr").count() == 4 and page.locator("#outcome-rows tr").count() == 5, "case / outcome tables")
	need(page.locator("#four-list li").count() == 4, "four records")
	need("已确认的转录原文" in page.text_content("#stored-body"), "stored body")
	need("def _stage(" in page.text_content("#code-stage") and "def build_draft_session(" in page.text_content("#code-wiring"), "code")
	need("def create_progress_note_draft(" in page.text_content("#code-service"), "service code")
	for name, needle in CASE_OUTPUT.items():
		page.click(f'.case-btn[data-key="{name}"]')
		need(page.get_attribute(f'.case-btn[data-key="{name}"]', "aria-pressed") == "true", f"pressed {name}")
		need(needle in page.text_content("#case-out"), f"case output {name}")
	page.locator("#cases").screenshot(path=str(shots / "cases-conflict.png"))
	page.click('.case-btn[data-key="首次创建"]')


def check_tests_and_demos(page: object) -> None:
	counts = page.eval_on_selector_all("#test-rows tr td:nth-child(3)", "t=>t.map(x=>parseInt(x.textContent))")
	need(sum(counts) == 40 and len(counts) == 7, f"test sum {sum(counts)} rows {len(counts)}")
	commands = page.eval_on_selector_all("#demo-list .cmdline code", "c=>c.map(x=>x.textContent)")
	need(len(commands) == 15, f"cmd count {len(commands)}")
	need(page.locator("#demo-list .s8-does").count() == 14, "every demo command has an explanation")
	for selector in (".s8-goal", ".s8-judge", ".s8-judge .ifnot"):
		need(page.locator(f"#demo-list {selector}").count() == 9, f"every demo has {selector}")
	need(page.locator("#demo-parts tr").count() == 7, "command parts table")
	for command in commands:
		need(command in README, f"cmd not in README {command}")
	page.locator("#demo-list .copy").nth(1).click()
	need(page.evaluate("navigator.clipboard.readText()") == commands[1], "clipboard")
	outputs = page.eval_on_selector_all("#demo-list pre", "p=>p.map(x=>x.textContent).join('\\n')")
	for text in ("is_replay=False", "is_replay=True", "IDEMPOTENCY_CONFLICT", "CONFIRMATION_REQUIRED", "VERSION_CONFLICT",
			"RESOURCE_UNAVAILABLE", "ACCESS_DENIED", "outcome=failed", "<W8>/var/draft-demo-01/drafts.sqlite3", "OK (skipped=4)"):
		need(text in outputs, f"demo output {text}")
	for list_id in ("done-list", "unverified-list", "later-list"):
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
		page.goto(PAGE10.as_uri())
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
