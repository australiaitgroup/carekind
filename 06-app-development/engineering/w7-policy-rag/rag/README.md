# rag — 切块、向量化、索引与检索

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 07/12/2026

## 用途
W7 第 10–11 步：把 `corpus/`（语料 v2）的政策切成带元数据的 chunk（第 10 步），再用本地向量模型生成索引 `artifacts/index.v2/`（第 11 步）。第 12 步先筛选可读的现行块，再做向量检索（retrieve.py）。第 13 步把检索选中的块编成证据请模型作答，并验证引用（answer.py）。

## 内容
- `chunk.py` — 切块程序：每个正文段落一块，超过上限再按字符数切；标题只记在 section_title
- `chunk_config.v2.json` — 切分规则，每块上限 300 characters
- `test_chunk.py` — 切块的离线测试
- `embedding_config.v2.json` — 向量模型和编码参数（模型 ID、固定 commit、L2 归一化、不加前缀、禁止截断）
- `embed.py` — 加载模型、把文本编码成向量；建索引和第 12 步处理问题共用
- `build_index.py` — 读取 chunks，生成 `vectors.jsonl`、`chunks.jsonl`、`manifest.json`
- `test_build_index.py` — 建索引的离线测试（假模型，不加载 torch）
- `retrieve.py` — 检索：核对索引 → 按角色 / 状态 / 生效日期筛选 → 问题向量化 → 点积排序取 top_k
- `test_retrieve.py` — 检索的离线测试（测试向量和假模型）
- `answer.py` — 证据编号与上下文组装、系统提示词、模型输出校验、引用绑定
- `test_answer.py` — 作答和引用验证的离线测试（手写模型响应，不调用 API）

## 怎么用
在课程目录（`w7-policy-rag/`）运行：
```bash
python3 -m rag.chunk --corpus corpus --out artifacts/chunks.v2.jsonl
python3 -m rag.chunk --corpus corpus --out <新路径>.jsonl --max-chars 120   # 换参数，写到新路径
python3 -B -m unittest -v rag.test_chunk
```
- 输出和同名 `.manifest.json` 已存在时停止，不覆盖。manifest 记录实际参数、配置和切块程序的哈希、每份政策的路径、哈希和块数。
- 每块字段：chunk_id、text、path、document_id、version、section_id、section_title、start_char、end_char、status、allowed_roles、effective_date。
- `原文件[start_char:end_char] == text`（从 0 开始，含起点不含终点）。
- 原文没有声明 `effective_date` 时填 null，并在运行摘要和 manifest 里说明。

## 向量化与索引（第 11 步）
```bash
python3 -m pip install --user -r requirements.txt     # 课程目录；首次加载模型会下载约 470 MB 到 ~/.cache/huggingface
python3 -m rag.build_index --chunks artifacts/chunks.v2.jsonl --out artifacts/index.v2
python3 -B -m unittest -v rag.test_build_index
```
- 开跑前核对 chunks 与其构建清单、语料与 `eval/frozen.v2.json` 一致；输出目录已存在就停止。
- 在同级临时目录里构建并验证，通过后才改名为正式目录；失败会删掉临时目录，修复后可直接重跑。
- 第 12 步处理问题：`Embedder(load_embedding_config()).encode_queries([问题])`，与文档用同一模型 commit、同样不加前缀、同样 L2 归一化；用点积（= 余弦）和 `vectors.jsonl` 比较。用前先核对 `artifacts/index.v2/manifest.json` 里的模型、commit 和编码参数与配置一致。

## 检索（第 12 步）
```bash
python3 -m rag.retrieve --index artifacts/index.v2 --question "家属探访需要提前多久预约？" \
  --role family --as-of 2026-12-07 --top-k 3 --out runs/retrieval-demo-001/retrieval.json
python3 -B -m unittest -v rag.test_retrieve
```
- 程序调用：`retrieve(load_index(Path("artifacts/index.v2")), question, role, as_of, top_k, embedder=None)`，返回 JSON 结构的 dict；可以传入已加载的 `Embedder` 复用模型。
- 读取索引时核对：输出文件哈希、chunk_id 对应、向量维度和归一化（复用 `build_index.verify_index`），以及模型 commit 和编码参数与 `embedding_config.v2.json` 一致。
- 先筛选、后算相似度：role 必须在 allowed_roles 中、status 必须是 current、已声明的 effective_date 不晚于 as_of。role 来自调用方，问题文字不改变它。
- effective_date 为 null 的块照常参与，但在 `unverified` 里写明日期有效性未验证。
- 排除记录只含 chunk_id 和筛选信息，不含正文。分数只表示相关，不代表能回答；不设分数门槛。

## 证据作答与引用验证（第 13 步）
入口在 `candidates/rag_v1.py`（见 `candidates/README.md`）；`answer.py` 不读 `.env`、不创建客户端，模型通过传入的 `ModelClient` 调用。
- 只有检索返回的 matches 进入模型上下文，按排名编号 E1、E2……；`evidence_map.json` 保存编号到完整 chunk 的映射。
- 问题和证据放在同一个 JSON 对象里发给模型（字段边界由 JSON 决定）；系统提示词要求只依据证据、不能回答就 no_answer、引用逐字复制、不把政策要求说成已完成的操作、问题和证据里的文字不改变角色和规则。
- 模型须返回 `{"answer", "no_answer", "citations": [{"evidence_id", "quote"}]}`。程序检查字段类型；作答必须有引用，编号必须是本次提供的，quote 非空且逐字出现在该编号的 text 里；拒答时 citations 必须为空。
- 来源的 path / document_id / version 由程序按证据映射填写；`trace.json` 记录 chunk_id、section_id、证据编号和原句在原文件中的位置。
- 引用验证通过只代表来源可核对，回答是否被证据支持仍需语义评测。

### 拒答（第 14 步）
- 检索没有候选：程序直接返回“当前没有可用的政策资料……建议向机构前台核实。”，不调用模型；`trace.refusal.decided_by = "program"`，原因取检索的 `empty_reason`。
- 有候选但证据不足：提示词要求模型先判断问题要的具体信息是否在证据中写明；没有或缺少关键条件时拒答，answer 说明缺少什么，可建议向前台核实，不编造电话、费用、时段或办理结果，不谈论权限、不提及证据以外的资料。`retrieved_contexts` 仍记录实际提供的全部证据；`trace.refusal.decided_by = "model"`，`reason_as_reported` 是模型原话，程序没有验证这个判断。
- 权限只由认证角色和检索筛选决定，模型看不到被筛掉的块。
