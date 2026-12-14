# W8 第 02 步：教学边界、环境和依赖

Owner: Alex（课程维护人） · Status: Draft · Last reviewed: 12/12/2026

> 读者：老师和学员。本文件确定这堂课做到哪里、用什么技术、在哪里运行。
> 第 01 步的现状盘点见 [data-inventory.md](data-inventory.md)；本文件不重复调查。
> 本步只准备环境，**没有实现任何业务功能**：没有合成数据、没有 service、没有 MCP server、没有数据库。
> 阅读版网页：[2 scope-and-decisions.html](2%20scope-and-decisions.html)（展示用，以本文件和实际配置为准）。

## 1. 本课做到哪里

| # | 目标能力 | 做什么 | 当前状态 |
|---|---|---|---|
| 1 | 读取住户上下文 | 按 ID 读取一位合成住户的基本信息和照护要点 | 后续实现 |
| 2 | 读取班次任务 | 读取某个班次里分配给某位员工的合成照护任务 | 后续实现 |
| 3 | 搜索政策 | 通过 bridge 调用 W7 的 `retrieve()`，按角色和日期筛选后检索政策 | 后续实现（W7 检索本步未重新验证） |
| 4 | 创建待人工审核的 Progress Note Draft | 根据一份已确认转录创建 Draft，状态固定为"待审核" | 后续实现 |

"后续实现"的意思是：本步只确定目标和技术，**以上四项都还没有代码**。

## 2. 本课不做什么

主线**不**引入：
- Agent loop（模型自己决定连续调用哪些工具）
- Remote MCP（经网络访问的 MCP 服务）和 OAuth 登录
- 新的语音识别
- 用 LLM 生成文书内容
- 连接任何真实客户系统（CMS）

工具由人通过 CLI 显式调用（本地 stdio 方式），不由模型自动调用。

## 3. 本课的几个定义

第 01 步发现 PRD 里没有 Task 这个实体，也没有"已确认转写"这个对象（见 [data-inventory.md §3.2、§3.4](data-inventory.md)）。为了让课程能往下做，本课先给出**教学定义**。它们只在本课使用，**不是产品定义**，不改变 [PRD](../../../../docs/PRD.md) §6。

### 3.1 Task（照护任务）
一条合成照护任务，关联三样东西：**一位住户**、**一个班次**、**一位被分配的员工**。

> 例子（虚构）：早班里，员工"示例护理员 A"被分配给住户"示例住户 01"，任务是"协助早餐"。

### 3.2 已确认转录
一段口述转录**经过人检查后确认**的那个具体文字版本。
- 确认针对的是**某一个版本**的文字。
- 文字被修改后就是新版本，**必须重新确认**；旧的确认不能沿用到新版本上。

> 例子：转录 v1 写"早餐吃了一半"，员工检查后确认 v1。之后有人把它改成"早餐吃了大半"，产生 v2；v2 还没确认，不能用来创建 Draft。

### 3.3 确认转录 ≠ 审核 Draft
这是两个不同的动作，由人分别完成：

| 动作 | 确认的是什么 | 结果 |
|---|---|---|
| 确认转录 | "这段文字和我说的话一致" | 得到一份已确认转录，可以作为 Draft 的依据 |
| 审核 Draft | "这条记录可以作为正式记录" | **本课不实现**。Draft 一直停在"待审核" |

### 3.4 Draft 保持待审核
- 本课创建的 Draft 状态固定为**待审核**。
- 系统**不自动确认**，也**不发布**到任何客户系统。
- 依据：根目录 `AGENTS.md` 关键约束 1（Human-in-the-loop），[PRD §9](../../../../docs/PRD.md) 护栏 G1。

## 4. 教学角色（简化）

本课只用两个角色，沿用 W7 的 `family` / `staff`（W7 源码 `eval/contract.py` 的 `ROLES`）：

| 角色 | 能做什么 |
|---|---|
| `family` | 只搜索允许 family 阅读的政策 |
| `staff` | 搜索政策；后续步骤里按**所属机构**和**分配范围**读取住户、任务，并创建 Draft |

- 这是**教学权限方案**，不实现产品的全部角色（产品角色以 PRD 为准）。
- 角色由调用程序传入，不从问题文字里读取（与 W7 `retrieve()` 的规则一致）。

## 5. 技术选择

| 项目 | 选择 | 用途 | 选择理由 |
|---|---|---|---|
| Python | **3.12.12**，解释器 `/opt/homebrew/bin/python3.12`（Homebrew） | 运行全部代码 | 本机已有，不需要下载新运行时。W7 固定的 `torch==2.8.0` 在 PyPI 上只发布了 cp39–cp313 的 wheel（2026-12-12 查询），系统默认的 Python 3.15 没有对应安装包，所以不用 3.15 |
| 运行环境 | W8 自己的 `.venv`（在 W8 目录里） | 和其他项目、全局 Python 隔离 | 每个人装的版本一致；删掉 `.venv` 重建即可，不影响别的项目 |
| MCP | 官方 MCP Python SDK **`mcp==2.3.0`** | 后续步骤把 service 暴露成 MCP 工具（本地 stdio） | 2026-10-02 发布的最新正式版：PyPI 和 GitHub release 都没有标预发布，也没有被撤回（yanked）。没有选 `main` 分支或 `2.0.0rc1` |
| 政策检索依赖 | `sentence-transformers==5.1.2`、`transformers==4.57.6`、`torch==2.8.0` | 后续 bridge 调用 W7 检索 | 与 W7 `requirements.txt` 和 `index.v2/manifest.json` 记录的版本完全一致；**不升级**，否则问题向量和已建索引可能不在同一空间 |
| JSON | 标准库 `json` | 合成住户、班次、任务、转录的输入文件（第 03 步起） | 不需要额外安装，老师和学员能直接打开阅读 |
| SQLite | 标准库 `sqlite3`（本机 SQLite 3.55.0） | 后续持久化 Draft、版本、幂等记录和审计 | Python 自带；**不安装**同名的 pip 包 |
| 测试 | 标准库 `unittest` | 后续步骤的测试 | 与 W7 一致，不额外安装 pytest |

**MCP 2.x 的一个变化要注意**：v1 的 `FastMCP` 在 2.x 改名为 `MCPServer`，导入方式是 `from mcp.server.mcpserver import MCPServer`。网上很多 v1 教程里的 `from mcp.server.fastmcp import FastMCP` 在 2.3.0 下会直接报错（本步在 `.venv` 里实际试过）。

**没有安装的 W7 依赖**：`openai`、`python-dotenv`。W7 用它们调用模型；W8 主线不调用 LLM，所以不装。

## 6. 依赖文件和依赖锁

| 文件 | 内容 |
|---|---|
| [`pyproject.toml`](../pyproject.toml) | 项目名 `carekind-w8`，Python 范围 `>=3.12,<3.13`，四个直接依赖（精确版本），包在 `src/carekind_w8` |
| [`requirements.lock`](../requirements.lock) | 实际解析、安装并通过 `pip check` 的全部精确版本（含间接依赖），共 59 个包 |
| [`.gitignore`](../.gitignore) | 忽略 `.venv`、凭证文件、Python 缓存、SQLite 数据库和 `var/` 运行目录 |

- **生成方式**：2026-12-12 在 W8 `.venv` 里运行 `pip install -e .`，再用 `pip freeze --all --exclude-editable` 导出（去掉 pip 自身）。`setuptools` 留在锁里，因为 torch 在 Python 3.12 上声明依赖它。
- **适用平台**：只在 **macOS arm64（Apple Silicon）+ CPython 3.12** 上验证过。Intel Mac、Windows、Linux **未验证**；torch 等包的安装文件因平台而异，可能需要在该平台重新解析。
- **重建命令**（在 W8 目录运行）：
	```bash
	python3.12 -m venv .venv
	.venv/bin/python -m pip install -r requirements.lock
	.venv/bin/python -m pip install --no-deps -e .
	```
- **安全检查**：锁文件只有 `包名==版本`，没有凭证、本机路径或私有下载地址（本步用 grep 检查过）。

## 7. 怎么复用 W7（只读）

W8 **不复制** W7 的 RAG 代码，也**不修改** W7 的源码、冻结清单、索引或运行记录。后续步骤会写一个 bridge 模块来调用 W7；本步**没有实现 bridge**，只确定做法。

### 7.1 找到 W7
- W7 目录 = W8 目录的同级 `w7-policy-rag/`。位置从 W8 代码文件自身的路径推算（`Path(__file__).resolve()`），**不依赖终端当前目录**。
- 因此 W8 必须用可编辑方式安装（`pip install -e .`），让包的文件仍在仓库的 `src/` 里。
- 要用到的 W7 资源（都用绝对路径传入）：
	- 模块：`rag/retrieve.py`（`load_index()`、`retrieve()`），它会再导入 `rag/embed.py`、`rag/build_index.py` 和 `eval/contract.py`
	- 配置：`rag/embedding_config.v2.json`（W7 的 `embed.py` 用自己的文件位置找它，同样不依赖当前目录）
	- 索引：`artifacts/index.v2/`（`manifest.json`、`chunks.jsonl`、`vectors.jsonl`）

### 7.2 导入方式：避免和通用的 `rag` / `eval` 包冲突
W7 的目录里没有 `__init__.py`，模块之间用 `from rag.embed import …`、`from eval.contract import …` 互相导入。也就是说，W7 依赖顶层名字 `rag` 和 `eval`，而这两个名字很通用，容易和别的包撞名。约定如下：
1. W8 自己的代码只放在 `carekind_w8` 包里，**不建**名为 `rag`、`eval`、`candidates`、`providers` 的顶层包。
2. **只有 bridge 一个地方**把 W7 目录放进 `sys.path`（放在最前面），其他 W8 代码只通过 bridge 调用 W7。
3. 放入之前先用 `importlib.util.find_spec` 确认环境里没有别的 `rag` / `eval` 包；导入之后核对模块的 `__file__` 确实在 W7 目录里。
4. 导入 W7 时不写 `.pyc` 缓存（`sys.dont_write_bytecode = True`），避免在 W7 目录里产生新文件。

本步的 doctor 已经用同样的方法在独立子进程里试过导入 `rag.retrieve` 和 `eval.contract`：没有同名包冲突，两个模块都来自 W7 目录，W7 目录里也没有留下新文件。

### 7.3 还没解决的问题
- **W7 文件名不一致**：清单和代码写的是 `artifacts/chunks.v2.jsonl`，磁盘上是 `chunks.v2.json`。重新切块、重建索引和 `rag.test_build_index` 会受影响，现有 `index.v2` 不受影响。**本步没有修复**，等老师决定改名还是更新引用（同 [data-inventory.md](data-inventory.md) 待确认问题 1）。
- **W7 真实检索未重新验证**：本步只检查了文件存在、模块能导入、向量模型的本地缓存存在，**没有加载模型、没有执行检索**。不能说"检索已验证"。
- **14/12/2026 补充（第 07 步）**：W7 连接模块（`src/carekind_w8/adapters/w7_loader.py`、`w7_policy.py`）已按 7.2 的约定实现，并用本机缓存的向量模型做了真实检索对照："家属探访需要提前多久预约？" family、staff 两个角色，W7 原始入口和 W8 连接模块的命中、顺序、分数、原文和出处一致（详见 [w7-policy-bridge.md](w7-policy-bridge.md) §9）。上面一条只描述第 02 步当时的状态，保留不删。W7 文件名问题仍未修复；本步检查时 W7 工作区里 `chunks.v2.json` 显示为已删除、`chunks.v2.jsonl` 未跟踪，这是本步之前就有的改动，不是第 07 步造成的，也不影响 `index.v2`。

## 8. 维护人和待确认事项

- **课程维护人：Alex**。只负责维护这份课程练习，**不是**产品数据的 owner。
- **生产审计保留期仍待确认**。两份文档说法不一致：
	- [Shift PRD §7](../../../../docs/prds/2026-10-04-shift-capture-and-resident-records.md#L236) 写"≥ 7 年"
	- [数据保留表第 19 行](../../../../04-security/data-classification-and-retention.md#L19) 写"≥ 12 个月（建议 7 年）"
	
	本课**不实现自动清理**，也**不替产品决定保留期**。
- 第 01 步其他待确认问题（[data-inventory.md](data-inventory.md) 最后一节）不在本步处理。

## 9. 环境检查

本步新增了一个只读的环境检查命令（doctor）。运行方法和怎么看结果见 [W8 README](../README.md)。

**2026-12-12 实际运行结果**（在 W8 目录和另一个目录各运行一次，结果相同）：
- 通过 23 项，警告 1 项，失败 0 项，退出码 0。
- 唯一的警告是 7.3 里的 W7 文件名问题。
- doctor 明确列为"尚未验证"的有：W7 真实检索、W7 离线测试、W8 bridge / service / MCP server、SQLite 数据库文件。

"环境已准备好"只表示**依赖装好了、能导入、文件在**，**不表示**检索或任何业务功能已经可用。

## 10. 下一步

第 03 步：建立合成数据（住户、班次、任务、转录）。本步**没有**提前创建这些文件。
