"""W8 第 06–07 步：数据访问接口（ports）的真实实现。

- json_fixtures.py：从 fixtures JSON 读取住户、班次、任务、转录（固定快照）
- sqlite_store.py：把 Draft、版本、防重复提交记录和审计写进本地 SQLite
- w7_loader.py、w7_policy.py、w7_policy_mapping.py（第 07 步）：经 W7 自己的检索程序做真实政策检索，只返回证据片段
业务 service、权限策略、MCP 都不在这里。
"""
