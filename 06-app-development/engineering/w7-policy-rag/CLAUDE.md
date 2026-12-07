# CLAUDE.md — W7 Policy RAG 课程练习

> 层级：子部门 / 功能区 · 路径：`06-app-development/engineering/w7-policy-rag/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 7 周课程练习：基于合成政策文档的 RAG（版本过滤 + 角色权限）。教学用途，不是 App 代码。

## 在这里通常要做的事
- 按课程步骤维护 `corpus/` 语料，后续步骤再加检索代码

## 本目录特有的规则（在根目录规则之外）
- 所有语料必须是虚构的教学资料，不放真实机构、人员、住户或内部信息
- 一次只做当前课程步骤要求的内容，不提前实现后续功能

## 关键文件
- corpus/ — 政策语料
- eval/ — golden cases（jsonl + md，内容一致）
- providers/ — 模型调用脚本；配置见 .env.example（.env 不提交）
- candidates/ — 问答候选程序（baseline、rag_v1），在课程目录用 `python3 -m candidates.<名字>` 运行；两者都已在 eval/run.py 注册
- rag/ — 切块（`python3 -m rag.chunk`）、建索引（`python3 -m rag.build_index`）、检索（`python3 -m rag.retrieve`）、证据作答与引用验证（rag/answer.py）；向量化只走 rag/embed.py
- artifacts/ — 生成产物，不手工编辑、不覆盖
- runs/ — 运行记录，已存在就不覆盖
- reports/ — 比较和评分报告，只用已有运行结果；人工分数不由 AI 代填

## 不要做
- 不要把这里的代码或语料当作产品功能放进 App submodule

## 相关
- ../CLAUDE.md
