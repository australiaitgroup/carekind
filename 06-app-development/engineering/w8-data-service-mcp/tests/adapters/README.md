# W8 tests/adapters

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 06 步：JSON 读取和 SQLite 写入的专项测试。第 07 步：W7 连接模块的专项测试。共用契约测试只检查"接口规矩"，这里再检查真实存储特有的情况。

## 内容
- `support.py` — 测试设施：在临时目录写 JSON、复制真实 fixtures、在临时数据库里装让插入失败的触发器、数行数
- `test_json_fixtures.py` — 读真实 fixtures；文件缺失、JSON 损坏、字段无效都报错；固定快照在磁盘文件改动后不变
- `test_sqlite_store.py` — 不覆盖已有文件；提交后用新连接和另一个 Python 进程读回；中途失败、成功审计失败、没提交就退出都不留东西；两个连接抢同一个防重复编号；数据库约束
- `test_adapter_boundaries.py` — 依赖方向：adapters 不用 import 语句导入 cli / MCP / W7，domain 和 ports 不导入 adapters
- `w7_support.py` — 第 07 步测试设施：在临时目录复制 / 裁剪 / 改坏 W7 的 index.v2；`VectorEchoEmbedder` 是**测试替身**，不是模型，只能证明调用和转换
- `test_w7_policy.py` — 第 07 步：字段转换、日期未验证、unverified 只含返回片段、内部诊断不外露、正常空结果、坏索引和模型缺失、索引和模型复用
- `test_w7_loader.py` — 第 07 步：W7 路径、换工作目录、导入不加载模型、同名包冲突、同进程复用、W7 目录没有新增文件

## 怎么用
从仓库根目录开始：
```bash
cd 06-app-development/engineering/w8-data-service-mcp
.venv/bin/python -m unittest tests.contracts.test_storage_adapters tests.adapters.test_json_fixtures tests.adapters.test_sqlite_store tests.adapters.test_adapter_boundaries -v
```
2026-12-14 实测 56 项全部通过。所有文件都建在临时目录里，测试结束自动删除。

第 07 步：
```bash
.venv/bin/python -m unittest tests.contracts.test_w7_policy_contract tests.adapters.test_w7_policy tests.adapters.test_w7_loader -v
```
2026-12-14 实测 30 项 `OK (skipped=3)`。这些测试**不加载真实向量模型**；真实检索对照见 W8 README "运行第 07 步"的演示 4。
