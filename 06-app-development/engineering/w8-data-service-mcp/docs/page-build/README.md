# W8 网页生成脚本（docs/page-build/）

Owner: Alex（课程维护人） · Status: Draft · Last reviewed: 14/12/2026

## 用途
生成和检查第 07 步的阅读版网页 `docs/7 w7-policy-bridge.html` 、第 08 步的 `docs/8 permission-matrix.html` 、第 09 步的 `docs/9 read-services.html` 和第 10 步的 `docs/10 create-draft-service.html`。网页里的输出、测试数量和代码片段都来自实际运行和源码，由这里的脚本取数、嵌入；**不会自动同步**，代码、W7 索引或 README 命令改了要重新运行。第 01–06 步的网页是在维护人的临时目录里生成的，生成脚本不在仓库里；但第 02–06 步网页里"运行命令"部分的逐条解释（目的 / 做什么 / 怎样判断）由这里的 `explain_commands.py` 注入。

## 内容
- `capture7.sh` — 按 W8 README「运行第 07 步」的命令原样运行演示，把输出（本机路径换成 `<W8>`）、unittest -v、变异检查、时间保存到 `var/page7-capture/`；演示生成的运行目录随后移进去，老师的 `var/` 保持干净。会加载本机缓存的向量模型（离线），不下载、不调用生成式模型
- `capture_raw7.py` — 直接调用 W7 `retrieve()`，保存原始结果（含 filtering 等内部诊断），供网页对比"W7 原始结果"和"W8 对外结果"
- `mutate7.py` — 变异检查：故意改坏连接模块 8 处，确认测试失败，每处改完都恢复
- `build7.py` — 读取 `var/page7-capture/`、源码和 W7 原文，核对命令与 README 一致、测试数与 -v 输出一致，生成网页
- `page7.template.html`、`page7.js` — 网页模板和交互脚本（样式沿用第 06 页）
- `spec7.py` — 网页"本步文件图"的数据
- `filemap.js` — 各步页面共用的文件图组件（嵌入页面）
- `explain_data.py` — 第 02–06 步每条命令的解释数据：目的、这条命令做什么、怎样判断（应该看到 → 说明）、如果不一样。只写命令实际做的事和实际输出（14/12/2026 重新运行过 doctor、pip check、validate_fixtures 和各步测试）
- `explain_commands.py` — 把上面的数据注入第 02–06 步网页末尾（用标记包住，可重复运行，只替换自己那一段）；命令必须能在 W8 README 里找到，否则停止
- `check_explain.py` — 用 Chromium 检查第 02–06 步：每条命令都有解释、判断框数量、旧提示已隐藏、没有脚本错误和外部请求、375 / 1280 宽无横向溢出、字号 ≥ 14px
- `check7.py` — 用 Chromium（Playwright）检查网页：链接、按钮、步进、复制、文件图、四种宽度、最小字号、外部请求
- `capture8.sh` — 第 08 步：按 W8 README「运行第 08 步」的命令原样运行 access_demo（不加载模型），保存输出、本步和全部 unittest -v、时间到 `var/page8-capture/`；演示的运行目录随后移进去
- `build8.py` — 读取 `var/page8-capture/`、fixtures 原文和 access/ 源码，用 `build_trusted_identity` 实际算出四个身份的范围（并和第 05 步手写范围比较），核对命令与 README 一致、测试数与 -v 输出一致、演示说法能在输出里找到，生成第 08 步网页
- `page8.template.html`、`page8.js`、`spec8.py` — 第 08 步网页模板、交互脚本、文件图数据
- `check8.py` — 第 08 步网页的浏览器检查（复用 check7.py 的文件图、宽度和字号检查）
- `capture9.sh` — 第 09 步：按 W8 README「运行第 09 步」的命令原文（eval）运行 direct_demo 的 8 个场景、本步和全部 unittest -v、真实 W7 冒烟测试，保存到 `var/page9-capture/`；演示的运行目录随后移进去
- `build9.py` — 读取 `var/page9-capture/`、read-services.md 的表格和 services/ / wiring.py 源码，只读读回演示审计库（确认 0 个 Draft）、确认 fixtures 没有改动，核对命令、测试数和演示说法后生成第 09 步网页
- `page9.template.html`、`page9.js`、`spec9.py`、`check9.py` — 第 09 步网页模板、交互脚本、文件图数据、浏览器检查
- `capture10.sh` — 第 10 步：按 W8 README「运行第 10 步」的命令原文（eval）运行 draft_demo 8 个场景的 13 条演示命令、本步和全部 unittest -v，保存到 `var/page10-capture/`；演示的运行目录随后移进去
- `build10.py` — 读取 `var/page10-capture/`、create-draft-service.md 的表格和 create_draft.py / wiring.py 源码，只读读回演示库（1 个 Draft、8 行审计）和两个故障库（0 个 Draft、1 行 failed），核对正文哈希、fixtures 快照、命令、测试数和演示说法后生成第 10 步网页
- `page10.template.html`、`page10.js`、`spec10.py`、`check10.py` — 第 10 步网页模板、交互脚本、文件图数据、浏览器检查

## 怎么用（在 W8 目录）
```bash
sh docs/page-build/capture7.sh                      # 先确认 var/page7-capture/ 和 var/policy-compare-01 等不存在
.venv/bin/python docs/page-build/build7.py
<装了 playwright 的 python> docs/page-build/check7.py <截图目录>   # 最后一行 problems: none
```
第 08 步：
```bash
sh docs/page-build/capture8.sh                      # 先确认 var/page8-capture/、var/access-demo-01、var/access-fault-01/02 不存在
.venv/bin/python -B docs/page-build/build8.py
<装了 playwright 的 python> -B docs/page-build/check8.py <截图目录>   # 最后一行 problems: none
```
第 09 步（演示 5、7 和冒烟测试会离线加载向量模型）：
```bash
sh docs/page-build/capture9.sh                      # 先确认 var/page9-capture/、var/direct-demo-01、var/direct-fault-01、var/direct-audit-fault-01 不存在
.venv/bin/python -B docs/page-build/build9.py
<装了 playwright 的 python> -B docs/page-build/check9.py <截图目录>   # 最后一行 problems: none
```
第 10 步（不加载模型）：
```bash
sh docs/page-build/capture10.sh                     # 先确认 var/page10-capture/、var/draft-demo-01、var/draft-fault-01/02 不存在
.venv/bin/python -B docs/page-build/build10.py
<装了 playwright 的 python> -B docs/page-build/check10.py <截图目录>  # 最后一行 problems: none
```
第 02–06 步的命令解释：
```bash
.venv/bin/python -B docs/page-build/explain_commands.py
<装了 playwright 的 python> -B docs/page-build/check_explain.py <截图目录>   # 最后一行 problems: none
```
重新生成第 04–06 步网页、或改了 README 里这些命令以后，要重新运行这两条。

W8 的 `.venv` 没有装 Playwright，本课不为网页检查加依赖；维护人用的是本机另一个装了 Playwright 和 Chromium 的 Python。
