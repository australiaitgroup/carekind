"""W8 第 09 步：三个只读业务服务。

- resident_context.py — getResidentContext
- shift_tasks.py — getShiftTasks
- policy_search.py — searchPolicy
- responses.py — 把一次调用包成第 04 步约定的响应（request_id、ok、result / error）

service 只依赖 domain、ports 和 access：数据、检索和审计对象由组装入口（carekind_w8.wiring）创建后经构造参数传入；
每次调用接收可信身份（第 08 步）、request_id 和原始请求。"只读"指不改住户、任务、转录等业务数据，每次调用仍写一条审计。
"""
