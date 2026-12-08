# CLAUDE.md — providers

> 层级：功能区 · 路径：`06-app-development/engineering/w7-policy-rag/providers/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W7 练习的 LLM 调用脚本（openai 客户端 + python-dotenv，OpenAI 兼容接口）。

## 本目录特有的规则（在根目录规则之外）
- 配置只从课程目录 `.env` 读取（`LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`），不覆盖已有环境变量；不打印、不保存密钥或请求头
- 只发送 `corpus/` 的合成教学语料；任何真实住户、客户或员工数据都不能发给外部模型
- 运行记录写到 `../runs/<run-id>/`，已存在就停止，不覆盖
- 配置缺失或调用失败要明确报错，不伪造回答
- 未经用户同意，AI 不要替用户运行会调用 API 的脚本

## 关键文件
- smoke_test.py — 单政策单问题冒烟测试

## 不要做
- 不要在这里加检索、批量跑 golden cases 或评分（除非课程步骤要求）
