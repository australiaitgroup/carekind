"""第 07 步变异检查：故意改坏连接模块的 8 处，确认测试会失败；每处改完都恢复原文件。

在 W8 目录运行：.venv/bin/python docs/page-build/mutate7.py
输出每行"抓到 · 说明"或"漏掉 · 说明"。不做"导入时不关闭 .pyc"这一项：它会真的往 W7 目录写文件。
"""

import subprocess
import sys
from pathlib import Path

ADAPTERS: Path = Path("src/carekind_w8/adapters")
TEST_MODULES: tuple[str, ...] = (
	"tests.adapters.test_w7_policy", "tests.adapters.test_w7_loader", "tests.contracts.test_w7_policy_contract",
)
# (文件, 原文, 改成, 说明)：原文必须在文件里只出现一次
MUTATIONS: tuple[tuple[str, str, str, str], ...] = (
	("w7_policy_mapping.py", "unverified=unverified_effective_date_notes(hits, query.as_of),", "unverified=tuple(raw_notes),",
		"原样转出 W7 的 unverified（泄露未返回的块）"),
	("w7_policy_mapping.py", "effective_date_verified=effective_date is not None,", "effective_date_verified=True,",
		"没有生效日期也标成已验证"),
	("w7_policy_mapping.py", '\t\tcheck_matches(raw["matches"], policy_role, query.top_k)\n', "", "不核对 W7 的输出"),
	("w7_policy_mapping.py", "no_match_reason=None if hits else no_match_reason(policy_role, query.as_of),", "no_match_reason=None,",
		"空结果不写原因"),
	("w7_policy.py", "\t\t\t\tself._embedder = embedder\n", "", "模型不复用"),
	("w7_policy.py", "\t\t\tif self._index is None:\n", "\t\t\tif True:\n", "索引不复用"),
	("w7_loader.py", "\tcheck_no_foreign_packages(w7_dir)\n", "", "导入前不查同名包"),
	("w7_loader.py", "\t\t\tcheck_loaded_modules_come_from(resolved, w7_module_names())\n\t\t\treturn cached",
		"\t\t\treturn cached", "复用时不复核模块来源"),
)


def run_tests() -> bool:
	completed = subprocess.run([sys.executable, "-B", "-m", "unittest", *TEST_MODULES], capture_output=True, text=True)
	return completed.returncode == 0


def main() -> int:
	missed = 0
	for file_name, original, mutated, label in MUTATIONS:
		path = ADAPTERS / file_name
		source = path.read_text(encoding="utf-8")
		if source.count(original) != 1:
			raise SystemExit(f"{file_name} 里找不到唯一的原文：{label}")
		path.write_text(source.replace(original, mutated), encoding="utf-8")
		try:
			passed = run_tests()
		finally:
			path.write_text(source, encoding="utf-8")
		missed += passed
		print(f"{'漏掉' if passed else '抓到'} · {label}")
	return 1 if missed else 0


if __name__ == "__main__":
	sys.exit(main())
