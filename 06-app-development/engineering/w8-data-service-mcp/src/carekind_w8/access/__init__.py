"""W8 第 08 步：可信身份、权限规则和审计规则（纯规则，供后续 service 复用）。

- identity.py：受控入口给的 principal_id + 同一份快照的人员资料 → TrustedIdentity（Principal + AccessScope）
- permissions.py：权限矩阵；第一层角色 → ACCESS_DENIED，第二层对象可见性 → RESOURCE_UNAVAILABLE
- source_checks.py：创建 Draft 前对住户、任务、转录的关联、版本、确认检查
- audit.py：allowed / denied / failed 的记录规则、读取流程 run_audited_read、草稿事务失败时的处理
只导入标准库、carekind_w8.domain、carekind_w8.ports；不读文件，不导入 SQLite、MCP、W7、adapters 或 cli。
"""
