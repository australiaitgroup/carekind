# CLAUDE.md — carekind_w8.cli

> 层级：功能模块 · 路径：`06-app-development/engineering/w8-data-service-mcp/src/carekind_w8/cli/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W8 的命令行入口：`doctor.py`（只读环境检查）、`validate_fixtures.py`（只读合成数据校验）、`storage_demo.py`（第 06 步课堂演示）、`policy_demo.py` / `policy_compare.py`（第 07 步政策检索演示和 W7 / W8 对照）、`access_demo.py`（第 08 步权限检查演示）、`direct_demo.py`（第 09 步直接调用三个只读 service）、`draft_demo.py`（第 10 步直接调用 createProgressNoteDraft）。

## 本目录特有的规则（在根目录规则之外）
- doctor 只读：不打印密钥或环境变量，不安装依赖，不下载模型，不连接 API，不写数据库或业务数据
- 必要项失败返回退出码 1；W7 已知问题只标警告，不能显示成"全链路通过"
- 依赖版本要求只从已安装项目的元数据（pyproject.toml）读取，不在代码里重复写版本号
- 导入 W7 模块要在 `-I -B` 子进程里做，避免污染当前进程和在 W7 目录写 .pyc
- "尚未验证"列表要随课程进度如实更新：doctor 自己仍不检索，所以"W7 真实检索"一条保留，只说明真实对照在 policy_demo compare（2026-12-14 已改）
- validate_fixtures 只读：不修改、不修复数据；合法 0、有错误 1、找不到目录 2。"未确认""修改后待重新确认"是合法状态，不能报错。错误信息必须写明文件、记录 ID、字段和原因。它是第 03 步的最小数据约定，不要把它扩展成第 04 步的 domain schema
- storage_demo 只是存储演示，不是业务功能：不检查权限和确认状态；必须显式给 --run-dir；init 遇到已有文件拒绝（退出码 2），不清空、不覆盖；故障触发器只装在 fail 新建的故障演示库里；只打印数据库路径、行数和合成记录，不打印环境变量或密钥
- access_demo：输出标【权限检查演示】或【规则检查演示】，不能写成业务功能已执行；--principal 是受控入口（本地教学身份注入，不是登录）；check 的审计库没有就新建、已有就追加，不清空；audit-fault 的故障触发器只装在它新建的故障库里，已有文件拒绝（退出码 2）；身份无法建立退出码 2，被拒绝 1；内部原因只在课堂展示
- direct_demo：只经 wiring.build_read_session 组装，不绕过 service；--principal 是受控入口；请求原样交给 service（JSON 解析不了也交给 service 在审计边界内拒绝）；call 的审计库没有就新建、已有就追加；两个故障演示只接受全新目录（已有文件退出码 2），故障只放在演示自己新建的索引副本和故障库里；搜政策前先打开离线模式；不创建 Draft、不接 MCP
- draft_demo：只经 wiring.build_draft_session 组装，不绕过 service；--principal 是受控入口；请求原样交给 service；create 的数据库没有就新建、已有就追加；show 只读（mode=ro），是教学取证视图不是业务接口；fault 只接受全新目录（已有文件退出码 2），触发器只装在它新建的故障库里；不加载模型，不确认、不发布草稿，不接 MCP
- policy_demo：输出必须用【实际检索结果】【未验证】【故障】区分；--role 只是教学输入；compare / fault 必须给 --run-dir，拒绝 W7 里的目录和已有文件的目录（退出码 2）；main 先打开离线模式再做任何事；不调用生成式模型、不生成回答

## 关键函数（大函数登记）
- `check_w7_imports() -> list[CheckResult]` — 在独立子进程导入 `rag.retrieve`、`eval.contract`；先查 `rag`/`eval` 是否被其他包占用，再核对模块文件都在 W7 目录。不调用 retrieve
- `main(argv: list[str] | None = None) -> int` — 运行全部检查并打印；有失败项返回 1
- validate_fixtures `validate_fixtures_dir(fixtures_dir: Path) -> ValidationReport` — 先读取并检查结构（有错就停，不做关联检查），再按 ID 建索引做关联检查；不变量：只读，结构错误时 `relations_checked` 为 False
- validate_fixtures `RelationChecker.run() -> list[Issue]` — ID 唯一、引用存在、机构与班次分配一致（同一机构不等于已分配）、转录与任务一致、版本与 current_version、确认针对真实版本且确认人属于同一机构、manifest 清单与记录数；引用不存在时只报一次，跳过依赖它的一致性检查
- validate_fixtures `transcript_state(transcript: Record) -> tuple[str, str]` — 只看确认记录是否针对 current_version，得出三种合法状态之一

## 测试与验收
- policy_demo：没有单独的单元测试；它调用的连接模块由 tests/adapters/test_w7_*.py 覆盖；2026-12-14 全部子命令实际运行（含从 /tmp 启动、模型缺失），输出保存在 docs/7 w7-policy-bridge.html
- 第 02 步验收（2026-12-12）：W8 目录和另一个目录各运行一次，通过 23 · 警告 1 · 失败 0；用系统 Python（未装项目）运行，退出码 1
- doctor 还没有自动化单元测试
- direct_demo：没有单独的单元测试；它调用的 service 和 wiring 由 tests/services/ 覆盖；2026-12-14 八个场景实际运行，输出保存在 docs/9 read-services.html
- draft_demo：没有单独的单元测试；它调用的 service 和 wiring 由 tests/drafts/ 覆盖；2026-12-14 八个场景（15 条命令）实际运行，输出保存在 docs/10 create-draft-service.html
- access_demo：没有单独的单元测试；它调用的规则由 tests/access/ 覆盖；2026-12-14 九个场景实际运行，输出保存在 docs/8 permission-matrix.html
- storage_demo：没有单独的单元测试；它调用的实现由 tests/adapters/ 和 tests/contracts/test_storage_adapters.py 覆盖；2026-12-14 五个演示实际运行，输出保存在 docs/6 storage-adapters.html
- validate_fixtures：`tests/test_validate_fixtures.py` 15 项（第 03 步验收 2026-12-12 全部通过），含 6 个必需负例；负例在临时目录里改坏副本

## 相关
- ../../../docs/scope-and-decisions.md §9
