"""第 07 步网页的取数：直接调用 W7 retrieve()，保存原始结果（含 filtering、unverified 等内部诊断），供网页对比"W7 原始结果"和"W8 对外结果"。

只给网页用，不属于 W8 的正式代码。会加载本机缓存的向量模型（离线模式）。
"""

import json
import sys
from dataclasses import asdict
from datetime import date

from carekind_w8.adapters.w7_loader import load_w7_modules
from carekind_w8.adapters.w7_policy import W7PolicySearch, require_offline_mode
from carekind_w8.domain.models import SearchPolicyInput

QUESTION: str = "家属探访需要提前多久预约？"
AS_OF: date = date(2026, 12, 14)


def main() -> None:
	require_offline_mode()
	modules = load_w7_modules()
	index = modules.retrieve_module.load_index(modules.default_index_dir, modules.default_config_path)
	bridge = W7PolicySearch()
	output = {"chunks": index.chunks, "raw": {}, "w8": {}}
	for role in ("family", "staff"):
		output["raw"][role] = modules.retrieve_module.retrieve(index, QUESTION, role, AS_OF, 3)
		output["w8"][role] = asdict(bridge.search(SearchPolicyInput(QUESTION, AS_OF, 3), role))
	json.dump(output, sys.stdout, ensure_ascii=False, indent="\t", default=str)


if __name__ == "__main__":
	main()
