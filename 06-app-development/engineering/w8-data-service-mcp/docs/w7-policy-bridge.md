# W8 第 07 步：接入 W7 真实政策检索

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 14/12/2026

> 本步新增一个**连接模块**（W7 bridge），让 W8 的 `PolicySearchPort` 真正调用 W7 的检索程序：筛选、问题向量化、排序都用 W7 自己的代码，连接模块只负责找到 W7、管理索引和模型、转换格式、把故障报出来。
> 只返回**证据片段**，不生成自然语言回答，不调用生成式模型。
> 本步**没有**实现权限策略（第 08 步）、业务 service、MCP。演示命令里的 `--role` 是教学输入，不代表认证系统已经实现。
> 网页阅读版：[`7 w7-policy-bridge.html`](7%20w7-policy-bridge.html)。

## 1. 在整条链里的位置

```
终端 / MCP（第 13–15 步，未做）
  → 业务 service（第 09–10 步，未做）：从可信身份算出 policy_role，调用 PolicySearchPort
    → 数据访问接口 ports/（第 05 步，已有；本步一个字都没改）
      → 内存 fake PreparedPolicySearch（第 05 步，只在测试里）
      → W7 连接模块 W7PolicySearch（本步）
        → W7 的 load_index() + retrieve()（W7 代码，只读复用）
```

调用关系：

```
SearchPolicyInput（question、as_of、top_k）+ policy_role
→ W7PolicySearch.search()                         adapters/w7_policy.py
→ W7 retrieve()：角色 / status / 生效日期筛选 → 问题向量化 → 余弦相似度排序
→ to_policy_search_result()                        adapters/w7_policy_mapping.py
→ PolicySearchResult（W8 第 04 步约定的格式）
```

## 2. 第 05 步的"准备好的结果"和本步的真实检索

| | 第 05 步 `PreparedPolicySearch`（fake） | 本步 `W7PolicySearch` |
|---|---|---|
| 数据从哪来 | 测试里手写的 3 个片段（抄自 W7 2026-12-07 的运行记录） | W7 的 `artifacts/index.v2`（5 个块，带向量） |
| 怎么"找" | 按 `(policy_role, question)` 原样查表，问题换一个字就查不到 | W7 先筛选，再用本机缓存的向量模型给问题编码，按余弦相似度排序 |
| `as_of` | 只回显，不参与筛选 | 参与 W7 的生效日期筛选 |
| 用在哪里 | 只在测试里，让 service 的测试不依赖 W7 | 真实检索；课堂演示 |
| 能证明什么 | 接口的形状和语义 | W8 能拿到 W7 的真实检索结果，并且和直接调用 W7 一致 |

内存 fake 和它的测试都保留，没有改动。

## 3. 一次检索经过什么（2026-12-14 实际运行）

以"家属探访需要提前多久预约？"、`as_of=2026-12-14`、`top_k=3` 为例：

1. **筛选**（W7 `filter_decision`）：索引里 5 个块，每一块检查三件事：角色在 `allowed_roles` 里、`status` 是 `current`、已声明的 `effective_date` 不晚于 `as_of`。
	- family：保留 3 块。`staff-roster@1.0`（只给 staff）和 `visiting@1.0`（已 retired）被排除。
	- staff：保留 4 块，多了 `staff-roster@1.0`。`visiting@1.0` 照样被排除。
2. **问题向量化**（W7 `Embedder.encode_queries`）：用 `paraphrase-multilingual-MiniLM-L12-v2`（commit `e8f8c211…`）把问题编码成 384 维、L2 归一化的向量。没有候选块时 W7 直接返回空结果，**不编码，也不加载模型**。
3. **排序**（W7 `rank_chunks`）：问题向量和每个候选块向量做点积（向量已归一化，点积就是余弦相似度）。分数高的排前面，同分按 chunk_id 排，取前 `top_k` 个。
4. **转换**（W8 `to_policy_search_result`）：转成 `PolicySearchResult`，去掉内部诊断（见 §4）。

实际结果：两个角色的前 3 名完全相同。staff 多出的 `staff-roster` 块分数低，没有进前 3：

| 排名 | relevance_score | chunk_id | 章节 |
|---|---|---|---|
| 1 | 0.6951 | visiting@2.0:sec-03:001 | 到场登记 |
| 2 | 0.6896 | visiting@2.0:sec-02:000 | 预约要求（"至少提前24小时"在这一块） |
| 3 | 0.3844 | visiting@2.0:sec-04:002 | 变更预约 |

真正回答问题的"至少提前24小时"只排第 2。第 1 名和问题相关，但并不回答"提前多久"。这正说明**分数只表示相关程度，不表示能不能回答问题**。

我们事先没有假定 family 和 staff 的结果一定不同。这个问题的结果相同。另一个问题"员工在哪里查看排班？"（`top_k=5`）：staff 返回 4 块，`staff-roster` 排第 3（0.3996）；family 返回 3 块，没有 `staff-roster`。

## 4. 为什么需要连接模块：W7 原始结果 → W8 约定格式

W7 `retrieve()` 返回的 dict 是给课程排查用的，里面有很多内部诊断。W8 对外的 `PolicySearchResult` 是第 04 步约定好的格式。

| W7 字段 | W8 字段 | 处理 |
|---|---|---|
| `matches[].rank`、`score`、`text` | `PolicyHit.rank`、`relevance_score`、`text` | 原样保留，分数不取整 |
| `document_id`、`version`、`section_id`、`section_title`、`chunk_id`、`path`、`start_char`、`end_char` | `PolicyHit.source`（`PolicySourceRef`） | 原样保留；`version` → `document_version` |
| `effective_date` | `effective_date` + `effective_date_verified` | `null` → `None` + `False`（未验证），不推断日期 |
| `index.path`、`manifest_sha256`、`model_id`、`model_revision` | `PolicyIndexRef` | 原样保留；路径相对 W7 目录 |
| `empty_reason` | `no_match_reason` | 只在没有片段时有值；用 W8 的统一写法（`ports/records.py` 的 `no_match_reason`，和内存 fake 相同） |
| `unverified` | `unverified` | **只为返回片段生成**（W8 统一写法 `unverified_effective_date_notes`）；W7 的列表只用来核对（见下） |
| `filtering`、`counts`、`timings_seconds`、`notes`、`question` | — | **不对外**：`filtering` 列出每个被排除的块和原因，`counts` 透露筛掉了几块 |

**为什么要筛 `unverified`**：W7 的 `unverified` 覆盖**所有候选块**，不只是返回的块。2026-12-14 的 staff 查询里，W7 列了 4 条，其中一条是没有返回的 `staff-roster@1.0:sec-01:000`。如果原样转出去，调用方就能从说明里知道还有哪些块存在。连接模块只为返回的片段生成说明，所以 W8 结果是 3 条。说明的写法和内存 fake 用的是同一个函数（`ports/records.py`），W7 的列表只用来核对：返回的未验证片段，W7 那边也必须有说明。

**连接模块还会核对 W7 的输出**（不重新筛选）：
- 回显的角色、日期、top_k、问题和请求一致；
- 排名从 1 连续递增，且片段数不超过 top_k；
- 返回块的 `allowed_roles` 含本次角色、`status` 是 current；
- 每个未验证片段都有说明；
- 空结果有原因。

任何一项不符就抛 `DataAccessError`，**不悄悄修补或删掉片段**。

## 5. 片段怎样对应政策原文：老师打开哪里核对

每个片段都带 `path` 和 `[start_char, end_char)`，用的是 Python 字符串下标，不是字节位置。核对方法：

1. 打开 `<W7>/corpus/visiting-current.md`（`<W7>` = `06-app-development/engineering/w7-policy-rag`）；
2. 取第 `start_char` 到 `end_char` 个字符，例如 `visiting@2.0:sec-02:000` 是 119–175；
3. 应该和片段正文一字不差。

`policy_demo search` 会自动做一遍这个核对，每个片段都打印"原文核对：一致"。2026-12-14 对索引里全部 5 个块核对过，都一致。

`document_id` + `version`（如 `visiting` v2.0）对应原文 front matter 里的版本；`section_id`、`section_title` 对应原文的章节标题。

## 6. 三个容易误解的地方

- **日期"未验证"**：index.v2 的 5 个块都没有声明 `effective_date`。W7 的处理是：照常参与检索（按 status=current 和权限），但在 `unverified` 写明"无法确认在 as_of 是否已生效"。W8 保留成 `effective_date=None`、`effective_date_verified=False`，演示输出标【未验证】。**不能把它说成"已生效"。**
- **相关性分数**：`relevance_score` 是问题和片段的余弦相似度。它只表示语义相关的程度，不是正确率，也不是"答案可信度"（`relevance_note` 每次都随结果返回）。W7 当前**没有分数门槛**：问题看起来不相关，也照样返回前 top_k 个候选。本步没有改变这一点。
- **空结果和故障**：
	- **空结果**是正常结果：该角色在该日期没有任何可读、current、已生效的块。`hits=()`，`no_match_reason` 写原因，不加载模型。用 index.v2 演示不出空结果（两个角色都有候选块），所以由测试用临时索引副本证明。
	- **故障**一律抛 `DataAccessError`，不能用空结果掩盖。故障包括：索引清单缺失、哈希不符、模型版本 / 维度 / 编码配置和索引不一致、配置文件缺失、模型缺失或加载失败、W7 导入冲突。后续 service 会把它转成 `DEPENDENCY_UNAVAILABLE`。

## 7. 路径、导入和模型生命周期

**找到 W7**：`adapters/w7_loader.py` 从自己的 `__file__` 推算，W8 目录 = `parents[3]`，W7 = W8 的同级目录 `w7-policy-rag/`，和终端当前目录无关。从 W8 目录和 `/tmp` 各运行过一次 compare，结果相同。

**导入 W7**：整个 W8 只有 `w7_loader.py` 管理 W7 导入（`sys.path` 也只在这里改；cli/doctor.py 只把同样的探测代码交给独立子进程）。做法按第 02 步 [scope-and-decisions.md](scope-and-decisions.md) §7.2：
1. 导入前检查：`sys.modules` 里已有的 `rag` / `eval` 必须来自 W7；还没导入的，用 `importlib.util.find_spec` 确认没有别的同名包。
2. 把 W7 目录放到 `sys.path` 最前面，临时打开 `sys.dont_write_bytecode` 后导入 `rag.retrieve`、`rag.embed`，所以不会在 W7 写 `.pyc`。
3. 导入后核对所有 `rag.*` / `eval.*` 模块都来自 W7。W7 的 `rag`、`eval` 是没有 `__init__.py` 的命名空间包，要逐个检查 `__path__` 里的目录。
4. 同一进程第二次调用直接复用，但仍会重新核对来源。所以自己导入的 W7 不会被当成冲突；被别人替换过的模块会被发现。

**索引校验**：直接复用 W7 的 `load_index()`，它会核对：
- 输出文件的 SHA-256；
- chunk_id 对应、向量维度和归一化（`verify_index`）；
- 模型 ID、版本、维度、max_seq_length 和编码配置（`check_index_matches_config`）。

W8 没有另写一份校验。

**模型生命周期**：
- 导入 W8 模块、创建 `W7PolicySearch` 时：什么都不加载，连 torch 都不导入（有子进程测试证明）。
- 第一次 `search()`：导入 W7，读取并校验索引。W7 真正要给问题编码时，才加载模型（`LazyEmbedder`）。
- 同一个实例之后的查询：复用同一份索引和模型。
- 加载失败不缓存，下一次查询会重新尝试。
- 模型只从本机缓存加载：加载前打开 Hugging Face 离线模式（`HF_HUB_OFFLINE=1`、`TRANSFORMERS_OFFLINE=1`）。如果 `huggingface_hub` 已经以联网模式导入，就拒绝加载。

**耗时**（2026-12-14，课程维护人的电脑，只作参考，不承诺固定比例）：
- 第一次查询约 2.1–3.4 秒：包括导入 torch 和 sentence-transformers、加载模型、读取索引。其中 W7 自己记录的模型构造时间约 0.3 秒，其余主要是导入库的时间。
- 同一实例之后的查询约 0.006 秒。

## 8. 测试

普通单测**不加载真实向量模型**。W7 的筛选、排序、索引校验是真实代码，只有"问题向量化"换成了【测试替身】`VectorEchoEmbedder`：它直接取索引里某一块的向量当作问题向量。所以这些测试只能证明：调用、转换、空结果和故障处理正确；**不能当作真实检索质量的证据**。

| 文件 | 项数 | 内容 |
|---|---|---|
| `tests/contracts/test_w7_policy_contract.py` | 5（运行 2，跳过 3） | 接到第 05 步 `PolicySearchContract`：<br>• 故障约定：索引目录不存在 → `DataAccessError`；<br>• `assert_policy_result_invariants`：两个角色 × top_k 1/3/5/10；<br>• 跳过的 3 项需要预先放入片段（fake 的能力），W7 连接模块不能预置数据，`-v` 输出会写明原因 |
| `tests/adapters/test_w7_policy.py` | 15 | 字段和真实索引记录一致、分数顺序、retired / 无权块不返回、日期未验证、`unverified` 只含返回片段、内部诊断不外露、转换核对（6 种 W7 输出不合约定）、正常空结果不加载模型、4 种坏索引、配置缺失、模型加载失败且不缓存、模型版本不符、角色不合法、索引和模型复用 |
| `tests/adapters/test_w7_loader.py` | 10 | W7 路径、换工作目录（子进程）、导入不加载模型、两种同名冲突（子进程）、W7 目录不存在、同进程复用、被替换的模块不会被复用、W7 目录没有新增文件、只有 w7_loader 改 `sys.path` |
| `tests/adapters/test_adapter_boundaries.py` | 2（已有，更新允许的标准库） | adapters 不用 import 语句导入 MCP、W7、模型或 cli |

坏索引都在临时目录的副本上制造。"空结果"用的临时副本只保留 staff 专用的那一块，并重算清单哈希，所以仍能通过 W7 的校验。

**变异检查**（2026-12-14）：故意改坏 8 处，全部被测试抓到。改坏的 8 处：
1. 原样转出 unverified；
2. 未验证日期标成已验证；
3. 不核对 W7 输出；
4. 空结果不写原因；
5. 模型不复用；
6. 索引不复用；
7. 不查同名包；
8. 复用时不复核来源。

"导入时不关闭 .pyc"这一项没有做变异：它会真的往 W7 写文件。

## 9. 真实检索对照（单独运行，不属于普通单测）

命令：`policy_demo compare`（完整步骤见 [W8 README](../README.md)「运行第 07 步」）。

做法：同一组 question、role、as_of、top_k，先直接调用 W7 原始 Python 入口，再经 W8 连接模块调用，逐字段比较。
- W7 原始入口是 `load_index()` + `retrieve()`，不传 embedder，W7 每次自己加载一份模型；
- W8 连接模块用自己的另一份索引对象和模型实例。

**2026-12-14 16:03 AEDT 实际结果**：

| 项 | 值 |
|---|---|
| 参数 | 问题"家属探访需要提前多久预约？"，as_of 2026-12-14，top_k 3，角色 family、staff |
| 索引 | `artifacts/index.v2`，manifest_sha256 `721fbf60399920e6f87b2bf6484d5f893d252098ac1597af140e703ecda6a090` |
| 模型 | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` @ `e8f8c211226b894fcb81acc59f3b34ba3efd5f42`，离线模式 |
| 环境 | Python 3.12.12，macOS arm64，sentence-transformers 5.1.2 / transformers 4.57.6 / torch 2.8.0 |
| family | 一致：片段、顺序、正文、出处、日期都相同，最大分数差 0（容差 1e-6） |
| staff | 一致：最大分数差 0；W7 原始 `unverified` 4 条（含未返回块），W8 结果 3 条 |
| 换工作目录 | 从 `/tmp` 启动再跑一次，结果相同，`working_directory` 记为 `/private/tmp` |
| 重复运行同一目录 | 拒绝（退出码 2），不覆盖 |
| 模型缺失（`HF_HOME` 指向空目录） | `DataAccessError：加载向量模型：模型缺失或加载失败（OSError）`，退出码 1，空目录里没有下载任何文件 |
| 坏索引（`fault`） | `DataAccessError：加载 W7 索引…（RetrievalError）`，W7 原索引没有改动 |

对照记录只写在 W8 的 `var/policy-compare-*/compare.json`（已被 .gitignore 忽略），不写进 W7。本步**没有**重复运行会调用生成式模型的 W7 问答评测。

**历史记录对比**：第 05 步 seed 里抄自 W7 2026-12-07 运行记录的分数（0.6951 / 0.6896 / 0.3844，as_of 2026-12-07）是【历史记录】。本步 2026-12-14 的实际结果和它取整后相同，但两者不是同一次运行。

## 10. 已实现 / 未验证 / 限制

**已实现**
- `W7PolicySearch`：实现 `PolicySearchPort.search(query, policy_role)`，复用 W7 的筛选、向量化、排序和索引校验；
- 结果转换；
- 空结果和故障分开；
- W7 导入管理；
- 模型和索引复用；
- 四个课堂演示（search、repeat、compare、fault）；
- 30 项新测试（3 项按设计跳过）。

**未验证**
- 只在 macOS arm64 + Python 3.12.12 上运行过；其他平台的分数可能有极小差别，没有测过。
- 只用一个主问题做了 W7 / W8 对照（family、staff 两个角色），另一个问题只做了演示，没有做对照。
- 多线程同时第一次查询时的模型加载只有锁保护，没有专门的并发测试。
- 网页只在 Chromium 里检查过（见网页末尾）。

**限制**
- `policy_role` 由调用方传入；本步不做认证、不做权限策略，演示的角色是教学输入。
- W7 没有分数门槛：不相关的问题也会返回片段，本步不改变这一点。
- index.v2 的 5 个块都没有 `effective_date`，所以生效日期筛选在真实数据上只表现为"未验证"，"已生效 / 尚未生效"两种情况只在转换测试里用 W7 形状的数据覆盖。
- 问题超过模型 128 个 token 时，W7 会报错（不截断），连接模块报 `DataAccessError`；W8 允许最多 200 个字符的问题，长问题可能触发这个错误。
- 打开离线模式会修改本进程的环境变量 `HF_HUB_OFFLINE`、`TRANSFORMERS_OFFLINE`。
- W7 目录会留在本进程 `sys.path` 的最前面（W7 的 `rag`、`eval` 是命名空间包，之后的子模块导入依赖它）。

**W7 现状说明**（以实际文件为准）：W7 的 `artifacts/` 目录现在有 `chunks.v2.jsonl`（git 显示 `chunks.v2.json` 已删除、`.jsonl` 未跟踪）。这一改动不是本步做的；第 02 步记录的文件名问题现在 doctor 显示为"文件已存在，需人工确认"。本步只读 `index.v2`，不受影响。

## 11. 本步文件

| 文件 | 作用 | 与谁配合 |
|---|---|---|
| `src/carekind_w8/adapters/w7_loader.py` | 找到 W7、检查同名冲突、导入 W7 模块且不写 .pyc、同进程复用 | 被 w7_policy.py 和 policy_demo 使用 |
| `src/carekind_w8/adapters/w7_policy.py` | `W7PolicySearch`：调用 W7 `load_index()` / `retrieve()`，管理索引和模型生命周期，故障 → `DataAccessError` | 实现 ports/interfaces.py 的 `PolicySearchPort` |
| `src/carekind_w8/adapters/w7_policy_mapping.py` | W7 结果 dict → `PolicySearchResult`；去掉内部诊断，只保留返回片段的说明 | 使用 domain/models.py 的类型 |
| `src/carekind_w8/cli/policy_demo.py` | 课堂演示：search / repeat / compare / fault | 调用 w7_policy、policy_compare |
| `src/carekind_w8/cli/policy_compare.py` | W7 原始入口 vs W8 连接模块的逐字段对照 | 被 policy_demo compare 调用 |
| `tests/adapters/w7_support.py` | 临时索引副本、【测试替身】VectorEchoEmbedder、CountingFactory | 被下面两个测试文件使用 |
| `tests/adapters/test_w7_policy.py`、`test_w7_loader.py` | 专项测试 | — |
| `tests/contracts/test_w7_policy_contract.py` | 接到第 05 步共用契约 | 复用 read_contracts.py |
| `docs/w7-policy-bridge.md`、`docs/7 w7-policy-bridge.html` | 本文档和网页 | 网页由 `docs/page-build/build7.py` 生成 |

另外改动的已有文件：
- `cli/doctor.py`：更新"尚未验证"清单的文字；
- `tests/adapters/test_adapter_boundaries.py`：更新允许的标准库；
- 各层 README / CLAUDE、W8 README、第 06 页的"下一步"链接、全景图第 06 / 07 步状态、changelog。

## 12. 下一步

第 08 步：权限策略。由可信身份算出 `policy_role` 和 AccessScope，service 再调用本步的 `W7PolicySearch`。本步没有提前实现。
