# CLAUDE.md — W8 fixtures

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/fixtures/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 03 步的全合成教学数据（JSON）。数据约定由 `src/carekind_w8/cli/validate_fixtures.py` 定义和检查；含义说明见 `docs/fixtures-guide.md`。

## 本目录特有的规则（在根目录规则之外）
- 只放虚构数据：名称写"示例"，不用真实人名、机构、住户或健康资料；转录只写日常、不含诊疗建议的场景
- 少而清楚：只为讲清一个关系才加记录，不为凑数量生成
- ID 稳定：已有 ID 不改名，文档、网页和测试都引用这些 ID
- 改完必须运行校验器，退出码 0；增删记录时同步 `manifest.json` 的 `record_count`
- 分配范围写在两处：`principals.json` 的 `assigned_shift_ids` 和 `shifts.json` 的 `assignments`，两边必须一致
- 转录确认只属于具体版本：修改文字要新增版本，保留旧版本和旧确认，不把旧确认改成新版本号
- "未确认""修改后待重新确认"是合法状态，不要为了"干净"补上确认
- 不在这里放故意损坏的数据（负例只在测试临时目录里）；不放 Draft、正式记录、审计记录或数据库
- 改了数据要同步 `docs/fixtures-guide.md`、`docs/3 fixtures-guide.html`（网页内嵌了数据副本）和测试里引用的 ID

## 关键文件
- manifest.json — 文件清单、版本、维护人、synthetic、example_now（固定示例时间）
- transcripts.json — 三种转录状态：TR-A01 已确认、TR-A02 未确认、TR-A03 编辑后待重新确认

## 不要做
- 不要把这些数据加入 W7 政策索引
- 不要把校验通过说成权限或业务功能通过
