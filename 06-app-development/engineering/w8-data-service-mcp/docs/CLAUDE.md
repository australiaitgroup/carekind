# CLAUDE.md — W8 docs

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/docs/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W8 的课程文档：第 01 步数据盘点、第 02 步教学边界与环境、第 03 步合成数据说明、第 04 步调用约定、第 05 步数据访问接口、第 06 步 JSON 读取和 SQLite 持久化、第 07 步 W7 政策检索连接、第 08 步共用的权限和审计规则、第 09 步三个只读 service、第 10 步 createProgressNoteDraft，各有 Markdown（来源）和 HTML（阅读版）。

## 本目录特有的规则（在根目录规则之外）
- 盘点（data-inventory）的状态只用四种写法：已有实现或数据 / 仅有设计文档 / 本次范围内未找到 / 尚未验证
- "已有实现"必须附可以打开的文件位置；"运行过"必须附运行记录；文件存在不等于已运行
- 找不到时写"在本次检查范围内未找到"，不断言其他位置不存在
- 链接用相对路径；改了文档里引用的 W7 文件、函数或字段后，重新核对它们是否存在、是否与源码一致
- 只写合成数据和设计依据，不写密钥、真实住户或员工信息
- data-inventory.html 只是展示：不能出现 Markdown 里没有的数字、状态或结论；Markdown 改了要手动同步网页，并在页面里保留"来源和不会自动同步"的说明；网页另用"含义待明确"标签提示待确认的对象，只能附加在四种状态旁边，不能替代它们
- 网页不引入 CDN、外部字体、框架或网络请求；动态内容用 textContent 写入，不把文本当 HTML 插入
- scope-and-decisions.html 同样只是展示：依据是 scope-and-decisions.md、W8 README、pyproject.toml、requirements.lock 和保存的 doctor 输出；检查结果要标明是快照和检查时间，不能写成实时结果；“后续实现”的能力不能显示为已完成；W7 已知问题不能显示为已修复；不在网页里放含个人目录的本机路径（用 `<W8>` 代替）、环境变量或密钥；状态标签用 通过 / 警告 / 失败 / 未验证 / 后续实现 / 待确认
- 改了依赖、doctor 输出或范围定义后，同步更新 Markdown、README 和网页；网页里的命令必须与 W8 README 一致
- fixtures-guide.html 的内容全部由内嵌的 fixtures JSON 副本和校验/测试的实际结果生成，不另写例子；fixtures 改了要重新嵌入并重新运行校验和测试，更新检查时间；员工视角只是浏览器里的展示，不能写成服务端权限；后续业务场景只能标"业务逻辑尚未实现"
- contracts.md / contracts.html 的输出例子必须由 domain 类构造或校验函数实际输出，并标明来源（已执行：输入校验 / 契约示例 / 构造示例 / W7 已保存的运行记录）；业务功能实现前不能写成已执行；按钮只切换例子，不能假装创建 Draft 或完成权限验证；字段、错误代码与 models.py、errors.py 保持一致
- repository-contracts.md / 5 repository-contracts.html：演示数据必须由内存 fake 实际运行生成（生成脚本还要核对接口操作名与 ports/interfaces.py 的 Protocol 一致、测试数量与 unittest -v 输出一致、命令与 W8 README 一致）；页面必须写明“内存实现和接口演示，没有读取业务 JSON、保存 SQLite 或执行 W7 检索”；只有 fake 通过时不能写成真实 adapter 已通过
- storage-adapters.md / 6 storage-adapters.html：演示输出、测试数量、变异检查和代码片段必须来自实际运行和源码（生成脚本核对命令与 W8 README 一致、测试数与 unittest -v 一致）；页面写明输出是静态快照、浏览器不能运行 Python；写入演示只能称为存储演示，不能写成业务功能；不能声称 SQLite 事务保护 JSON
- w7-policy-bridge.md / 7 w7-policy-bridge.html：输出全部来自 page-build/capture7.sh 的实际运行（var/page7-capture/），由 page-build/build7.py 生成；不要手改 HTML，改了 Markdown、README 命令或代码后重新运行 capture7 → build7 → check7；页面写明是静态快照，区分实际检索结果、测试替身、历史记录和未验证；分数只代表相关度；没在浏览器里做过的检查要写明
- permission-matrix.md / 8 permission-matrix.html：输出全部来自 page-build/capture8.sh 的实际运行（var/page8-capture/），由 page-build/build8.py 生成（范围由正式代码从 fixtures 实际算出）；不要手改 HTML；页面写明本地教学身份注入不是登录、演示是权限 / 规则检查不是业务功能、静态快照；第 09、10 步的 service 不能显示为已完成
- read-services.md / 9 read-services.html：输出全部来自 page-build/capture9.sh 的实际运行（var/page9-capture/），由 page-build/build9.py 生成（§1、§3、§4、§6 的表从 Markdown 解析；测试数与 -v 一致；命令与 README 一致）；不要手改 HTML；页面写明住户和任务数据只读、SQLite 审计会增加、没有 MCP、静态快照；第 10 步不能显示为已完成（页面只链接到第 10 步，不改第 09 步的快照内容）
- create-draft-service.md / 10 create-draft-service.html：输出全部来自 page-build/capture10.sh 的实际运行（var/page10-capture/），由 page-build/build10.py 生成（§1、§3、§4、§5、§6、§8 的表从 Markdown 解析；测试数与 -v 一致；命令与 README 一致；演示库只读读回 1 个 Draft、故障库 0 个）；不要手改 HTML；页面写明只创建待人工审核草稿、不调用模型、没有 MCP、静态快照、固定快照不解决实时并发；show 是教学取证视图不是业务接口
- 第 02–06 步网页"运行命令"部分的目的 / 做什么 / 怎样判断由 page-build/explain_commands.py 注入（页面末尾 cmd-explain 标记之间）；不要手改这一段，改 page-build/explain_data.py 后重新注入并运行 check_explain.py；重新生成这些页面后也要重新注入
- 每个步骤网页的"本步文件图"（`#filemap`，数据在 `#filemap-spec`）只列这一步实际新增或修改的文件，写法要能对上文件开头的说明、W8 README 和 changelog；“还没有”的后续实现只能用虚线框和“还没有，后续步骤”状态；图里的命令必须与 W8 README 一致；第 03 步页面里 fixtures 的用途和条数从内嵌的 manifest 副本生成。新增步骤时给新页面也加一张
- W8_map.html 是维护人做的全景图（图片 + 可点区域）：解释文字只能写代码和数据里有的事实（例如员工用 STAFF-A1 这类 ID，不起人名）；进度图例画在图片里，不要只改文字而让图例过时
- 网页文件名带步骤编号（`1 data-inventory.html` … `6 storage-adapters.html`，维护人 13/12/2026 改名）；链接里的空格写成 `%20`；新增步骤时同时在上一步页面加导航链接

## 关键文件
- data-inventory.md — 第 01 步数据盘点（检查日期 12/12/2026，提交 e093ae8）；内容来源
- 1 data-inventory.html — 同一份盘点的阅读版（单文件 HTML，内嵌 CSS/JS，离线可用）
- scope-and-decisions.md — 第 02 步教学边界、定义、技术与依赖、W7 复用方式；内容来源
- 2 scope-and-decisions.html — 第 02 步阅读版，含 12/12/2026 18:02 AEDT 的 doctor 快照
- fixtures-guide.md — 第 03 步合成数据说明（文件用途、数据链、三种转录状态、校验能证明什么）；内容来源
- 3 fixtures-guide.html — 第 03 步阅读版，内嵌 fixtures 副本和校验快照
- contracts.md — 第 04 步调用约定（输入输出、可信身份、错误规则）；JSON 例子由 domain 代码生成
- 4 contracts.html — 第 04 步阅读版
- repository-contracts.md — 第 05 步数据访问接口、写入约定、契约测试；内容来源
- 5 repository-contracts.html — 第 05 步阅读版（内存 fake 演示和测试快照）
- storage-adapters.md — 第 06 步 JSON 读取、SQLite 持久化、固定快照边界；内容来源
- 6 storage-adapters.html — 第 06 步阅读版（14/12/2026 13:43 AEDT 的演示和测试快照）
- w7-policy-bridge.md — 第 07 步 W7 政策检索连接：调用链、字段对应、未验证日期、空结果和故障、真实对照；内容来源
- 7 w7-policy-bridge.html — 第 07 步阅读版（14/12/2026 16:03 AEDT 的检索和测试快照）
- permission-matrix.md — 第 08 步可信身份、权限矩阵、来源检查、审计规则；内容来源
- 8 permission-matrix.html — 第 08 步阅读版（14/12/2026 17:41 AEDT 的演示和测试快照）
- read-services.md — 第 09 步三个只读 service：分工、调用链、对照、代码、演示、测试；内容来源
- 9 read-services.html — 第 09 步阅读版（14/12/2026 的演示和测试快照）
- create-draft-service.md — 第 10 步 createProgressNoteDraft：分工、创建链、三组概念、重放 / 冲突、提交和撤销、代码、演示、测试；内容来源
- 10 create-draft-service.html — 第 10 步阅读版（14/12/2026 18:23 AEDT 的演示和测试快照）
- page-build/ — 第 07、08、09、10 步网页的取证、变异检查、生成和浏览器检查脚本
- W8_map.html — W8 全景图（维护人 14/12/2026 新增），各步页面的文件图都链接到它

## 不要做
- 不要为了让盘点"好看"修改 W7 的文件；发现的问题写进缺口，交给用户决定
