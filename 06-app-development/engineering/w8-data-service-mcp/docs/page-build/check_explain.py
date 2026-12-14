"""浏览器检查第 02–06 步网页的命令解释（需要装了 Playwright 的 Python）。

用法（在 W8 目录）：~/miniconda3/bin/python -B docs/page-build/check_explain.py <截图目录>
检查：每条命令都有"做什么"、没有对不上的命令、判断框数量、旧提示已隐藏、没有脚本错误和外部请求、
375 / 1280 宽没有横向溢出、解释文字不小于 14px；并给每页"运行命令"区域截图。
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from explain_data import PAGES  # noqa: E402

DOCS: Path = Path(__file__).resolve().parents[1]
problems: list[str] = []


def need(condition: bool, message: str) -> None:
	if not condition:
		problems.append(message)


def expected_judges(page: dict, commands_on_page: list[str]) -> int:
	per_command = sum(1 for text in commands_on_page if "checks" in page["cmds"][text])
	return per_command + len(page.get("demos", {}))


def check_page(browser: object, name: str, page_data: dict, shots: Path) -> None:
	for width in (1280, 375):
		page = browser.new_page(viewport={"width": width, "height": 900})
		errors: list[str] = []
		page.on("pageerror", lambda error: errors.append(str(error)))
		page.on("request", lambda request: errors.append(request.url) if not request.url.startswith(("file:", "data:")) else None)
		page.goto((DOCS / name).resolve().as_uri())
		scope = page_data["scope"]
		commands = page.eval_on_selector_all(f"{scope} .cmdline code", "c=>c.map(x=>x.textContent.trim())")
		need(len(commands) > 0, f"{name}: 找不到命令")
		need(page.locator(f"{scope} [data-cx-missing]").count() == 0, f"{name}: 有命令没有解释")
		need(page.locator(f"{scope} .cx-does").count() == len(commands), f"{name}: 做什么 {page.locator(f'{scope} .cx-does').count()} != {len(commands)}")
		need(page.locator(f"{scope} .cx-judge").count() == expected_judges(page_data, commands), f"{name}: 判断框数量")
		need(page.locator(f"{scope} li > dl:visible, {scope} li > p.muted:visible, {scope} .s6-ok:visible").count() == 0, f"{name}: 旧提示没隐藏")
		need(not errors, f"{name}: 错误或外部请求 {errors}")
		overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
		need(overflow <= 0, f"{name} @{width}: 横向溢出 {overflow}px")
		smallest = page.eval_on_selector_all("[class^=cx-], [class^=cx-] *", "n=>Math.min(...n.map(x=>parseFloat(getComputedStyle(x).fontSize)))")
		need(smallest >= 14, f"{name} @{width}: 最小字号 {smallest}")
		region = page.locator(scope).first
		region.scroll_into_view_if_needed()
		region.screenshot(path=str(shots / f"{name.split()[0]}-{width}.png"))
		page.close()


def main() -> int:
	shots = Path(sys.argv[1])
	shots.mkdir(parents=True, exist_ok=True)
	with sync_playwright() as playwright:
		browser = playwright.chromium.launch()
		for name, page_data in PAGES.items():
			check_page(browser, name, page_data, shots)
		browser.close()
	print("problems:", "; ".join(problems) if problems else "none")
	return 1 if problems else 0


if __name__ == "__main__":
	sys.exit(main())
