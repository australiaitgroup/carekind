# CLAUDE.md — carekind_w8.domain

> 层级：功能模块 · 路径：`06-app-development/engineering/w8-data-service-mcp/src/carekind_w8/domain/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 04 步的数据契约：四个用例的输入输出、可信身份 Principal/Scope、错误代码。只定义形状和输入校验，不实现业务。说明文档 docs/contracts.md。

## 本目录特有的规则（在根目录规则之外）
- 只用标准库；不导入 MCP SDK、sqlite3、文件存储、W7（rag/eval）或 carekind_w8.cli。tests/test_domain_contracts.py 会检查
- service 的概念签名：可信 Principal + 用例输入 → 用例输出；Principal 不来自请求参数。请求里出现身份字段（role、organisation_id 等）或审核字段（confirmed、reviewer、status 等）一律 INVALID_ARGUMENT
- request_id 只用于追踪，不表示权限；idempotency_key 只用于创建 Draft 的重试
- 版本号和 top_k 不接受 bool；as_of 只接受 YYYY-MM-DD 的真实日期，不接受 datetime
- 创建结果只能是 status=draft、review_required=true（护栏 G1），不能有"已审核""正式记录"字样的字段
- 对外错误只用 ERROR_RULES 的固定说明；internal_detail 不进对外信息；不回显调用者传入的值；不存在和无权查看都是 RESOURCE_UNAVAILABLE
- 不在这里写数据查询、权限判断、转录确认判断、Draft 保存或幂等存储（后续步骤；权限在第 08 步）
- 改了字段或错误代码：同步 docs/contracts.md 和 `docs/4 contracts.html`，并重新跑测试

## 关键函数（大函数登记）
- `check_request_fields(raw: object, accepted: tuple[str, ...]) -> Mapping[str, object]` — 请求必须是对象、只含 accepted 字段且都给出；身份字段和审核字段给出专门原因
- `check_principal_shape(principal: Principal) -> None` — ID 格式、角色、每种角色只有自己的范围字段（staff 用 shift_assignments，family 用 related_resident_ids）；Principal 构造时调用，失败抛 InvalidPrincipalError（入口配置错误，不是调用者错误）
- `to_json_data(value: object) -> JsonValue` — dataclass/元组/日期/枚举转成 JSON 可表示的数据；不认识的类型报 TypeError
- `CreateProgressNoteDraftInput.request_fingerprint() -> str` — 除 idempotency_key 外四个字段的 SHA-256；同 key 不同指纹 = IDEMPOTENCY_CONFLICT

## 测试与验收
- tests/test_domain_contracts.py 26 项（2026-12-13 全部通过）；只验证契约，不是权限测试

## 相关
- ../../../docs/contracts.md
- ../../../docs/scope-and-decisions.md §3–4
