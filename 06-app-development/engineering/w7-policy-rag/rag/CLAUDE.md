# CLAUDE.md — rag

> 层级：功能模块 · 路径：`06-app-development/engineering/w7-policy-rag/rag/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W7 检索相关代码：第 10 步切块（chunk.py）、第 11 步向量化与建索引（embed.py、build_index.py）、第 12 步筛选后检索（retrieve.py）、第 13 步组装证据、验证回答并绑定引用（answer.py）。

## 本目录特有的规则（在根目录规则之外）
- `text` 必须等于原文件字符串 `[start_char:end_char]`：按原始字节 UTF-8 解码，不做换行转换，不改写原文
- 元数据只取 front matter 原值；没声明的（目前是 effective_date）填 null 并在摘要里说明，不推断
- 现行、废止、员工专用文件都要切，各自保留 status / allowed_roles；过滤交给检索阶段
- 相同语料和配置，chunk_id 和顺序必须一致（按文件路径排序；ID = document_id@version:section_id:序号）
- 产物不覆盖；换参数写新路径；改切分规则出新版配置，不改 chunk_config.v2.json
- 向量化只能通过 `embed.py` 和 `embedding_config.v2.json`：模型固定到配置里的 commit，文档和问题都不加前缀、都做 L2 归一化；不要在别处另写编码逻辑
- 超过 max_seq_length（128 token）的文本报错，不截断
- 检索必须先按 role / status / effective_date 筛选，再算相似度；role 只用调用方传入的认证角色，绝不从问题文字推断；排除记录不放正文
- effective_date 为 null 时不推断日期，结果里标"未验证"；不要加未经评测的分数门槛
- 索引在临时目录构建、验证后再改名；不覆盖已有索引；改模型或参数出新版配置和新索引目录；建好后按仓库规则在索引目录补 README.md、CLAUDE.md、AGENTS.md（不进 manifest 哈希）
- 只有 retrieve() 的 matches 进入模型上下文，按排名编号 E1…；来源字段由证据映射填写，不采用模型自报信息；引用必须逐字出现在所标证据的 text 里，拒答不带引用；引用验证通过不等于回答被支持
- 拒答两种来源要分开记录：无候选由程序确认（不调模型，固定拒答文字，不提被筛掉的资料）；有证据但不足由模型判断，trace 的 refusal 按模型原话记 `reason_as_reported`，不写成程序证明的事实；有返回块不代表可答，不加分数门槛
- 改代码后在课程目录运行 `python3 -B -m unittest -v rag.test_chunk rag.test_build_index rag.test_retrieve rag.test_answer`；改了 build_index.py 或 embed.py 后，已有索引 manifest 里的代码哈希就不再对应，要重建到新目录

## 关键函数（大函数登记）
- `split_blocks(text, body_start)` — 正文分成标题行和段落（连续非空行）；只产出原文下标
- `chunk_file(path, label, config) -> list[Chunk]` — 解析 front matter，按段落和字符数切块并附元数据
- `chunk_corpus(corpus_dir, config) -> dict[path, list[Chunk]]` — 跳过 README/CLAUDE/AGENTS，其余 .md 必须有 front matter；chunk_id 重复即报错
- `build_manifest(...)` — 记录参数、配置/程序/输入/输出哈希和块数
- `Embedder(config)`（embed.py）— 加载固定 commit 的模型并核对 snapshot 与维度；`encode_documents` / `encode_queries` 共用 `_encode`，检查 token 长度并验证每个向量
- `build_index(chunks_path, out_dir, config_path, make_embedder)` — 输入核对 → 临时目录构建 → `verify_index` 重新读取验证 → 改名；失败清理
- `load_index(index_dir, config_path) -> LoadedIndex`（retrieve.py）— 复用 verify_index，并核对模型和编码参数
- `filter_decision(chunk, role, as_of)` / `retrieve(index, question, role, as_of, top_k, embedder)` — 先筛选后排序；候选为空时不算问题向量，返回原因
- `answer_from_retrieval(question, retrieval, client, record) -> QaOutput`（answer.py）— 编号证据 → 请求 → 调用 → `parse_reply` 校验字段类型 → `bind_citations` 核对编号和逐字原句；无 matches 时跳过模型、返回无证据拒答

## 测试与验收
- 无空块、无重复 ID；范围取回原文；正文段落不丢；相同参数输出一致；长段落按字符切且无丢失；缺 front matter 或必填字段报错
- 作答：正确编号和原句生成合法 QaOutput；未知编号、跨块冒用原句、空引用、拒答带引用、格式错误都拒绝；无候选不调用模型；API 错误留下 error.json

## 不要做
- 不要在 rag/ 里直接创建 LLM 客户端或读取 .env：answer.py 只通过传入的 ModelClient 调用模型（真实客户端在 candidates/rag_v1.py）
- 不要改 corpus/、题库、baseline 或冻结清单
