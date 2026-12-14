# CLAUDE.md — W8 docs/page-build

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/docs/page-build/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 07 步网页 `docs/7 w7-policy-bridge.html`、第 08 步网页 `docs/8 permission-matrix.html`、第 09 步网页 `docs/9 read-services.html`、第 10 步网页 `docs/10 create-draft-service.html` 的取数、生成和浏览器检查脚本；以及第 02–06 步网页"运行命令"部分的逐条解释（explain_*.py）。不是 W8 的正式代码，不被 carekind_w8 包导入。

## 本目录特有的规则（在根目录规则之外）
- 网页内容只能来自 `var/page7-capture/`、`var/page8-capture/`、`var/page9-capture/`、`var/page10-capture/` 的实际运行输出、源码、fixtures 和 W7 原文；不手写例子、不编造数字
- capture7.sh 只运行 W8 README 里的命令；遇到已有的运行目录就停止，不覆盖；运行证据只写 W8 的 `var/`，不写 W7
- build7.py 必须保留这些断言：命令在 README 里、测试数和 -v 输出一致、变异 8 处全抓到、没有 `/Users/` 路径、没有残留占位符
- mutate7.py 改坏的只能是 W8 的连接模块，且必须在 finally 里恢复；不做会往 W7 写文件的变异（例如去掉 dont_write_bytecode）
- 不调用生成式模型；向量模型只从本机缓存离线加载
- 改了这里的脚本后，重新运行 capture → build → check，并在 changelog 里如实写 check 的结果

## 关键文件
- capture7.sh、capture_raw7.py、mutate7.py — 取数
- build7.py、page7.template.html、page7.js、spec7.py、filemap.js — 生成
- check7.py — 浏览器检查（需要装了 Playwright 的 Python）
- capture8.sh、build8.py、page8.template.html、page8.js、spec8.py、check8.py — 第 08 步网页；build8.py 必须保留断言：命令在 README 里、测试数与 -v 一致、A03 与 A99 对外错误一致、算出的范围等于第 05 步手写范围、没有 `/Users/`；页面不能把权限检查演示写成业务功能已执行
- capture9.sh、build9.py、page9.template.html、page9.js、spec9.py、check9.py — 第 09 步网页；build9.py 必须保留断言：命令在 README 里（capture9 用 eval 运行 README 原文）、测试数与 -v 和 read-services.md 一致、演示审计库 0 个 Draft、fixtures 无改动、家属结果没有 staff 片段、审计故障输出没有住户资料、没有 `/Users/`
- capture10.sh、build10.py、page10.template.html、page10.js、spec10.py、check10.py — 第 10 步网页；build10.py 必须保留断言：命令在 README 里（capture10 用 eval 运行 README 原文）、测试数与 -v、create-draft-service.md 和 README 一致、演示库 1 个 Draft / 1 个版本 / 1 条防重复提交记录 / 8 行审计、故障库 0 个 Draft 只有 failed、正文哈希等于 TR-A01 原文的 SHA-256 且不等于指纹、重放的 created_at 与首次相同、fixtures 无改动、没有 `/Users/`
- explain_data.py、explain_commands.py、check_explain.py — 第 02–06 步命令解释的数据、注入和浏览器检查；解释只能写命令实际做的事和实际输出，数字变了先重新运行命令再改数据；注入只替换 cmd-explain 标记之间的内容

## 不要做
- 不要把 Playwright 加进 W8 的依赖或锁文件
- 不要在网页里写"已在 Safari / Firefox 检查"，除非真的检查过
