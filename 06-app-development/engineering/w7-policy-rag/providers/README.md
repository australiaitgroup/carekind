# providers — 模型接入

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 07/12/2026

## 用途
W7 练习的模型调用脚本。目前只有一个最小冒烟测试：一份政策 + 一道问题，调用 DeepSeek（OpenAI 兼容接口）。

## 内容
- `smoke_test.py` — 读取 `corpus/visiting-current.md`，问"家属探访需要提前多久预约？"，打印回答，并把请求和响应存到 `runs/deepseek-smoke-001/`

## 怎么用
```bash
cd 06-app-development/engineering/w7-policy-rag
python3 -m pip install -r requirements.txt
cp .env.example .env   # 已有 .env 就不要复制，直接编辑，填写 LLM_API_KEY
python3 providers/smoke_test.py
```
- 运行目录已存在时脚本会停止；想重跑请先人工移走旧目录，或改用新的运行编号。
