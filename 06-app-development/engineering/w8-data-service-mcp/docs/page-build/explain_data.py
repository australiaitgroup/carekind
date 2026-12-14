"""第 02–06 步网页"运行命令"部分的逐条解释（目的、做什么、怎样判断）。

数据只写命令实际做的事和实际输出：14/12/2026 在 W8 .venv 重新运行过 doctor、pip check、
validate_fixtures 和各步测试；第 06 步演示的输出取自页面里 13:43 AEDT 的快照。
explain_commands.py 读这里的数据注入网页；check_explain.py 核对每条命令都有解释。
"""

Check = list[str]

CD: dict = {
	"goal": "让后面的命令找到 W8 的文件",
	"does": "从仓库根目录（clone 下来的 carekind 文件夹）进入 W8 课程目录。后面命令里的相对路径（.venv、requirements.lock、fixtures、tests、var）都以这里为起点。",
	"checks": [["没有任何输出，终端提示符里的目录名变成 w8-data-service-mcp", "已经在 W8 目录。不确定时运行 pwd，最后一段应该是 w8-data-service-mcp"]],
	"if_not": "提示 no such file or directory：你不在仓库根目录。先 cd 到 clone 下来的 carekind 文件夹再试。",
}

VALIDATE_DOES: str = ("只读地打开 fixtures/ 下的 JSON 文件：先检查每个文件的结构（字段齐不齐、类型对不对），"
	"再检查关联：ID 是否唯一，引用的员工、住户、班次是否存在，是否属于同一机构，转录和任务对不对得上，"
	"版本和确认记录是否一致，manifest 里写的条数对不对。不修改任何数据。")
VALIDATE_IF_NOT: str = ("有错误时逐条列出\"文件 · 记录 ID · 字段：原因\"，退出码 1，按提示改对应的 JSON。"
	"提示找不到目录（退出码 2）：你不在 W8 目录。")


def validate(goal: str) -> dict:
	return {
		"goal": goal,
		"does": VALIDATE_DOES,
		"checks": [
			["开头写着\"只读，不修改任何文件\"，接着列出每个文件的记录数", "读到的是 fixtures/ 里的合成数据（synthetic=True）"],
			["中间列出三条转录的状态，例如\"TR-A03：修改后待重新确认\"", "三种转录状态都是合法数据，不是错误"],
			["最后是\"结果：通过，0 个错误。\"，退出码 0", "数据结构和关联都对得上"],
			["最后一句\"这只说明数据结构和关联一致；权限……等业务逻辑尚未实现\"", "校验通过不等于权限或业务功能可以用"],
		],
		"if_not": VALIDATE_IF_NOT,
	}


def all_tests(goal: str, count_then: str) -> dict:
	return {
		"goal": goal,
		"does": ("自动找到 tests/ 下所有测试并逐项运行，-v 会逐项打印测试名字和结果。"
			"tests/ 里也包括后面步骤加的测试，所以现在的总数比这一步刚完成时多。普通测试不加载向量模型，几秒内跑完。"),
		"checks": [
			["每一项后面是 ... ok，少数是 ... skipped 并写明原因", "逐项通过；跳过的 3 项属于第 07 步，只适用于内存 fake，按设计跳过"],
			[f"最后是 Ran 173 tests 和 OK (skipped=3)（14/12/2026，已做到第 07 步）；{count_then}", "总数会随课程增加；只要最后是 OK，就说明前面各步都没有被改坏"],
		],
		"if_not": "出现 FAILED 或 ERROR：看列出的测试名和原因，测试文件名能对应到是哪一步的哪条规则被改坏了。",
	}


PAGE2: dict = {
	"scope": "ol.steps",
	"cmds": {
		"cd 06-app-development/engineering/w8-data-service-mcp": CD,
		"python3.12 -m venv .venv": {
			"goal": "给 W8 建一个独立的 Python 环境，装的包不影响电脑上的其他项目",
			"does": "用 Python 3.12 在 W8 目录里新建 .venv 文件夹，里面是一份独立的 Python 和空的包目录。之后所有命令都用 .venv/bin/python 运行，就会用这份环境。",
			"checks": [
				["没有输出，W8 目录里多了一个 .venv 文件夹", "环境建好了，但还是空的，下一步才装包"],
				["（可选）运行 .venv/bin/python --version，显示 Python 3.12.x", "用的是课程要求的 3.12"],
			],
			"if_not": "提示找不到 python3.12：本机没有 Python 3.12，请联系老师。不要改用系统默认的 Python 3.15：torch 2.8.0 没有 3.15 的安装包。",
		},
		".venv/bin/python -m pip install -r requirements.lock": {
			"goal": "把课程验证过的那一组依赖版本原样装进 .venv",
			"does": "按 requirements.lock 里写死的版本安装全部依赖（mcp、sentence-transformers、transformers、torch 和它们的依赖），不会自动换成更新的版本。第一次要下载 torch，比较慢。",
			"checks": [["最后一行是 Successfully installed …（已经装过时是 Requirement already satisfied …）", "锁文件里的包都装好了"]],
			"if_not": "报错时看最后几行。锁文件只在 macOS Apple Silicon + Python 3.12 上验证过，其他平台可能装不上，请找老师。",
		},
		".venv/bin/python -m pip install --no-deps -e .": {
			"goal": "让 Python 能找到 W8 自己的代码 carekind_w8",
			"does": "把 W8 目录本身以\"可编辑\"方式装进 .venv（-e .），之后改 src/carekind_w8 里的代码不用重装。--no-deps 表示不再安装依赖，依赖只以上一条的锁文件为准。",
			"checks": [["最后一行是 Successfully installed carekind-w8-0.2.0", "之后可以用 -m carekind_w8.cli.… 运行 W8 的命令"]],
			"if_not": "后面运行 doctor 时提示 No module named carekind_w8：这一条没装成功。确认自己在 W8 目录后再运行一次。",
		},
		".venv/bin/python -m pip check": {
			"goal": "确认装好的包之间版本互相兼容",
			"does": "检查 .venv 里每个包要求的依赖版本是否都满足。只检查，不安装也不修改。",
			"checks": [["输出 No broken requirements found.", "没有版本冲突"]],
			"if_not": "列出了冲突：说明有包被单独升级或降级。删掉 .venv，从建环境那一条重来；不要手动升级 sentence-transformers、transformers 或 torch。",
		},
		".venv/bin/python -m carekind_w8.cli.doctor": {
			"goal": "一次检查环境是否满足课程要求（只读）",
			"does": ("逐项检查：解释器是不是 .venv 里的 Python 3.12；依赖版本和能否导入；pip check；sqlite3；"
				"W7 目录和关键文件；向量模型本地缓存（只看在不在，不加载）；W7 的 rag / eval 能否导入、有没有同名包。"
				"只读：不安装、不联网、不写文件、不打印密钥。"),
			"checks": [
				["每一项前面是 ✅ 通过、⚠️ 警告或 ❌ 失败，最后一行是\"汇总：通过 X · 警告 Y · 失败 0\"", "失败 0 就说明环境可以用；警告是要知道、但不挡路的问题"],
				["第 6 节的快照（12/12/2026）是 23 项通过、1 项警告（W7 文件名问题）；14/12/2026 再运行是\"通过 24 · 警告 0 · 失败 0\"", "doctor 后来多了一项检查；W7 目录里现在有 chunks.v2.jsonl，那条警告变成了\"文件已存在（需人工确认）\"。两种结果都算正常"],
				["汇总后面写着\"不代表 W7 检索或业务功能已经验证\"", "doctor 只检查环境，不运行检索，也不测试业务功能"],
			],
			"if_not": "有 ❌：按那一行的提示处理，常见原因见 W8 README 的\"怎么看 doctor 的结果\"。最常见的是没用 .venv/bin/python 运行。",
		},
	},
}

PAGE3: dict = {
	"scope": "ol.steps",
	"cmds": {
		"cd 06-app-development/engineering/w8-data-service-mcp": CD,
		".venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures": validate("检查第 03 步的合成数据有没有写错、互相对不对得上"),
		".venv/bin/python -m unittest discover -s tests -v": all_tests(
			"运行全部自动测试，其中第 03 步的 15 项专门检查校验器本身没写错",
			"第 03 步刚完成时只有 tests/test_validate_fixtures.py 的 15 项，最后是 Ran 15 tests 和 OK。这 15 项在临时目录里把数据故意改坏，确认校验器能报出来"),
	},
}

PAGE4: dict = {
	"scope": "ol.steps",
	"cmds": {
		"cd 06-app-development/engineering/w8-data-service-mcp": CD,
		".venv/bin/python -m unittest tests.test_domain_contracts -v": {
			"goal": "只检查第 04 步写下的调用约定",
			"does": ("运行 tests/test_domain_contracts.py：手工构造各种合法和不合法的请求，检查合法的能通过，"
				"不合法的（空 ID、类型不对、不存在的日期、超范围的 top_k 和版本号）会被拒绝并写明字段和原因；"
				"七个错误代码能互相区分；内部诊断信息不会出现在对外说明里。不读 fixtures，不连数据库。"),
			"checks": [
				["每一项后面是 ... ok，最后是 Ran 26 tests 和 OK", "本步 26 项全部通过（14/12/2026 重新运行，结果相同）"],
			],
			"if_not": "出现 FAILED：看测试名，对应的是 src/carekind_w8/domain/ 里哪条约定被改了。",
		},
		".venv/bin/python -m unittest discover -s tests -v": all_tests(
			"运行全部测试，确认第 04 步没有影响其他步骤",
			"第 04 步刚完成时是 Ran 41 tests 和 OK"),
		".venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures": validate("确认第 04 步没有改坏第 03 步的数据"),
	},
}

PAGE5: dict = {
	"scope": "#commands",
	"cmds": {
		"cd 06-app-development/engineering/w8-data-service-mcp": CD,
		".venv/bin/python -m unittest tests.contracts.test_memory_fakes tests.contracts.test_seed_matches_fixtures tests.test_ports_boundaries -v": {
			"goal": "只跑第 05 步的检查：接口、内存 fake 和共用验收清单",
			"does": ("test_memory_fakes 让内存 fake 跑一遍共用验收清单（读取范围、None 和空列表的区别、存储故障、Draft 一起存下或一样都不存）；"
				"test_seed_matches_fixtures 核对 fake 用的种子数据和 fixtures 一致；test_ports_boundaries 检查接口不依赖 MCP、SQLite、文件读写或 W7。"
				"全部在内存里，不读业务 JSON，不写数据库。"),
			"checks": [
				["最后是 Ran 46 tests 和 OK", "本步新增的 46 项都通过（14/12/2026 重新运行，结果相同）"],
				["-v 输出里能看到 tests.contracts 开头的测试类", "新目录里的测试确实被收集到了，不能只看最后的 OK"],
			],
			"if_not": "测试数明显变少：可能是新目录少了 __init__.py，没有被收集。出现 FAILED：看测试名，对应的是哪条接口规则被改了。",
		},
		".venv/bin/python -m unittest discover -s tests -v": all_tests(
			"运行全部测试，确认第 05 步没有影响第 03、04 步",
			"第 05 步刚完成时是 Ran 87 tests 和 OK"),
		".venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures": validate("确认第 03 步的数据仍然通过校验（种子数据要和它一致）"),
	},
}

STORAGE: str = ".venv/bin/python -m carekind_w8.cli.storage_demo"

PAGE6: dict = {
	"scope": "#demo-list",
	"cmds": {
		"cd 06-app-development/engineering/w8-data-service-mcp": CD,
		f"{STORAGE} query": {"does": ("用 JSON 实现读取 fixtures/：第一次查询时一次读完 5 个 JSON 文件，固定成一份快照；"
			"然后用员工 STAFF-A1 的数据范围查三位住户：RES-A01（范围内）、RES-A03（存在，但不在范围）、RES-A99（不存在）。只读，不写文件。")},
		f"{STORAGE} init --run-dir var/storage-demo-01": {"does": "在 var/storage-demo-01/ 新建一个 SQLite 课堂数据库 classroom.sqlite3，建好四张表。遇到已有文件就拒绝，不清空、不覆盖。"},
		f"{STORAGE} save --run-dir var/storage-demo-01": {"does": ("从 fixtures 快照里取转录 TR-A01 的第 1 版，在一个事务里写入四样东西：草稿、草稿版本、防重复提交记录、成功审计，然后提交。"
			"这是存储演示：不检查权限，也不判断转录是否已确认。")},
		f"{STORAGE} show --run-dir var/storage-demo-01": {"does": "另起一个 Python 进程，用只读连接打开同一个数据库，数四张表的行数，再打印草稿、防重复提交记录和审计的内容。不修改数据库。"},
		f"{STORAGE} fail --run-dir var/storage-fault-01": {"does": ("新建一个独立的故障演示库 var/storage-fault-01/fault-demo.sqlite3，在里面装一个让\"插入防重复提交记录\"失败的触发器，再照演示 2 写入。"
			"草稿和版本插入事务以后，第三样插入失败，整个事务撤销。故障只装在这个库里，不影响演示 2 的库。")},
		f"{STORAGE} record-failure --run-dir var/storage-fault-01": {"does": "在同一个故障演示库里，用一个独立的短事务单独写一条失败审计（outcome=failed，error_code=DEPENDENCY_UNAVAILABLE）。它不在刚才被撤销的事务里，所以能留下来。"},
		f"{STORAGE} show --run-dir var/storage-fault-01 --fault-db": {"does": "用只读连接打开故障演示库（--fault-db 表示读 fault-demo.sqlite3，而不是 classroom.sqlite3），数四张表并打印审计内容。"},
		".venv/bin/python -m unittest tests.contracts.test_storage_adapters tests.adapters.test_json_fixtures tests.adapters.test_sqlite_store tests.adapters.test_adapter_boundaries -v": {
			"goal": "只跑第 06 步的检查",
			"does": ("让 JSON 和 SQLite 实现跑第 05 步那张共用验收清单（test_storage_adapters），再跑真实存储的专项检查："
				"坏文件、固定快照、另一个进程读回、回滚没有残留、两个线程抢同一个防重复编号、依赖方向。全部在临时目录里，结束后自动删除。"),
			"checks": [["最后是 Ran 56 tests 和 OK", "本步 56 项全部通过（14/12/2026 重新运行，结果相同）"]],
			"if_not": "出现 FAILED：看测试名；test_sqlite_store 失败多半和事务或防重复规则有关。",
		},
		".venv/bin/python -m unittest discover -s tests -v": all_tests("运行全部测试，确认前几步没有被改坏", "第 06 步刚完成时是 Ran 143 tests 和 OK"),
		".venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures": validate("确认 JSON 实现读的 fixtures 仍然通过校验"),
	},
	"demos": {
		"演示 1 · 从真实 fixtures 查询": {
			"goal": "看真实的 JSON 实现怎样读住户，以及\"不在范围\"和\"不存在\"为什么故意一样",
			"checks": [
				["读取的目录是 <W8>/fixtures，快照编号 snapshot_id=cfd3be3b4a628c66（本页下面保存的第 06 步输出是 66aeaecc38554e5b）", "读的是真实合成数据；本进程只用这一份快照，不会中途重读。第 08 步起快照多读了 principals.json，所以编号变了，fixtures 本身没有改"],
				["STAFF-A1 查 RES-A01 → ResidentRecord，并打印住户内容", "范围内的住户能读到"],
				["查 RES-A03 和 RES-A99 都是 → NoneType", "不在范围和不存在故意返回同样的结果，调用方分不出来，就不能借此推测别人范围里有哪些住户（第 05 步约定）"],
				["退出码 0", "只读演示，可以反复运行"],
			],
			"if_not": "出现 DataAccessError：fixtures 文件缺失或损坏，先运行 validate_fixtures 看是哪个文件。",
		},
		"演示 2 · 保存一组教学草稿数据": {
			"goal": "看四类数据怎样在一个事务里一起写进磁盘",
			"checks": [
				["init 显示数据库的完整路径，四张表都是 0 条", "新库建好了，里面是空的"],
				["save 显示\"已提交：DRAFT-DB-0001（status=draft，review_required=true，只是待审核草稿）\"", "写进去的只是待审核草稿，不是正式记录"],
				["四张表都是\"0 → 1，增加 1\"", "四样东西一起写进去了，没有只写一半"],
				["两条命令的退出码都是 0", "两步都成功"],
			],
			"if_not": "init 提示\"文件已存在，没有清空或覆盖\"（退出码 2）：这个目录用过了。换一个新目录，例如 var/storage-demo-02，演示 2、3 的命令都要一起改。",
		},
		"演示 3 · 另一个 Python 进程读回": {
			"goal": "证明数据真的存进了磁盘文件，而不是只在刚才那个程序的内存里",
			"checks": [
				["进程号（快照里是 28953）和演示 2 save 的进程号（28950）不同", "这是另一个程序，两个程序的内存不共享"],
				["仍然读到 1 / 1 / 1 / 1 条", "数据在 SQLite 文件里，写入的程序结束以后还在"],
				["草稿来源是 TR-A01 第 1 版、status=draft；审计 outcome=allowed；时间带 +11:00", "内容和写入时一致；+11:00 是澳洲东部夏令时"],
			],
			"if_not": "提示找不到数据库：先运行演示 2，并且 --run-dir 要和演示 2 一样。",
		},
		"演示 4 · 中途失败，读回没有残留": {
			"goal": "看写到一半失败时，已经插入的东西会不会留下",
			"checks": [
				["\"故障：插入防重复提交记录时失败。此时 Draft 和版本已经在同一个事务里插入了。\"", "失败发生在写到一半的时候"],
				["\"写入失败：commit：数据库写入失败，本次全部撤销\"", "程序报告了失败，没有假装成功"],
				["读回四张表都是 0 条（0 → 0，增加 0）", "先插入的草稿和版本也被撤销了，没有留下半份数据"],
				["退出码 0", "这个演示就是要让失败发生；按预期失败、撤销干净，演示就算成功"],
			],
			"if_not": "提示目录已有文件：var/storage-fault-01 用过了。删掉它（rm -r var/storage-fault-01），或换一个新目录；演示 5 要用同一个目录。",
		},
		"演示 5 · 单独记录失败审计": {
			"goal": "失败也要留下记录：失败审计单独提交，不跟着撤销",
			"checks": [
				["record-failure 显示\"单独记录一条 failed 审计（独立的短事务，不在被撤销的 Draft 事务里）\"", "失败审计用自己的事务提交"],
				["show 显示草稿、草稿版本、防重复提交记录都是 0 条，审计事件 1 条", "被撤销的数据没有回来，只多了这条失败审计"],
				["审计是 outcome=failed · error_code=DEPENDENCY_UNAVAILABLE，没有 outcome=allowed 那条", "原来的成功审计已经和草稿一起撤销了"],
			],
			"if_not": "提示找不到故障演示库：先运行演示 4，并且两条命令的 --run-dir 都要和演示 4 一样。",
		},
	},
}

PAGES: dict[str, dict] = {
	"2 scope-and-decisions.html": PAGE2,
	"3 fixtures-guide.html": PAGE3,
	"4 contracts.html": PAGE4,
	"5 repository-contracts.html": PAGE5,
	"6 storage-adapters.html": PAGE6,
}
