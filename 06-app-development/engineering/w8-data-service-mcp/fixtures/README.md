# W8 合成数据（fixtures）

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 12/12/2026

## 用途
第 03 步的教学数据：两个虚构机构的员工、家属、住户、班次、任务和转录。**全部虚构**，名称都写"示例"，不对应真实的人或机构，不含真实健康资料。

## 内容
| 文件 | 内容 | 记录数 |
|---|---|---|
| `organisations.json` | 机构 | 2 |
| `principals.json` | 操作人：角色（staff / family）、所属机构、分配范围 | 4 |
| `residents.json` | 住户 | 4 |
| `shifts.json` | 班次，以及每名员工在这个班次分配到哪些住户 | 2 |
| `tasks.json` | 照护任务：关联一个班次、一位住户、一名被分配的员工 | 4 |
| `transcripts.json` | 转录：各版本的文字，以及针对具体版本的人工确认 | 3 |
| `manifest.json` | 文件清单、数据集版本、维护人、synthetic 标记、固定示例时间、各文件记录数 | — |

## 怎么用
- 看懂这些数据：先读 [`../docs/fixtures-guide.md`](../docs/fixtures-guide.md)，或打开网页版 [`../docs/3 fixtures-guide.html`](../docs/3%20fixtures-guide.html)
- 改了任何文件后，在 W8 目录运行校验：`.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures`，退出码必须是 0
- 增删记录后同步修改 `manifest.json` 的 `record_count`
- 故意损坏的数据只放在测试的临时目录里，不放进这里
