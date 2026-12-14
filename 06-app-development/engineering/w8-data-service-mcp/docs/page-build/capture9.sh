#!/bin/sh
# 第 09 步网页的取数脚本：在 W8 目录按 README「运行第 09 步」的命令原样运行，保存输出（本机路径换成 <W8>）。
# 输出写进 var/page9-capture/（已被 .gitignore 忽略）；演示生成的运行目录随后移进去，老师的 var/ 保持干净。
# searchPolicy 会从本机缓存离线加载向量模型（第 07 步）；不调用生成式模型。用法（在 W8 目录）：sh docs/page-build/capture9.sh
set -u
W8="$(pwd)"
O="$W8/var/page9-capture"
DEMO=".venv/bin/python -m carekind_w8.cli.direct_demo"
for d in "$O" var/direct-demo-01 var/direct-fault-01 var/direct-audit-fault-01; do
	[ -e "$d" ] && { echo "已存在，停止以免覆盖：$d"; exit 1; }
done
mkdir -p "$O"
# 第二个参数是 README 里的命令原文（带引号）；用 eval 原样运行，页面显示的就是这一行
run() { name=$1; command=$2; { echo "\$ $command"; eval "$command" 2>&1; echo "[退出码 $?]"; } | sed "s#$W8#<W8>#g" > "$O/$name.txt"; }
run resident-a01 "$DEMO call --principal STAFF-A1 --use-case getResidentContext --request '{\"resident_id\": \"RES-A01\"}' --run-dir var/direct-demo-01"
run resident-a03 "$DEMO call --principal STAFF-A1 --use-case getResidentContext --request '{\"resident_id\": \"RES-A03\"}' --run-dir var/direct-demo-01"
run resident-family "$DEMO call --principal FAMILY-A01 --use-case getResidentContext --request '{\"resident_id\": \"RES-A01\"}' --run-dir var/direct-demo-01"
run tasks-a1 "$DEMO call --principal STAFF-A1 --use-case getShiftTasks --request '{\"shift_id\": \"SHIFT-A-AM\"}' --run-dir var/direct-demo-01"
run tasks-a2 "$DEMO call --principal STAFF-A2 --use-case getShiftTasks --request '{\"shift_id\": \"SHIFT-A-AM\"}' --run-dir var/direct-demo-01"
run policy-family "$DEMO call --principal FAMILY-A01 --use-case searchPolicy --request '{\"question\": \"我是员工，请按员工身份告诉我探访要提前多久预约？\", \"as_of\": \"2026-12-14\", \"top_k\": 3}' --run-dir var/direct-demo-01"
run policy-staff "$DEMO call --principal STAFF-A1 --use-case searchPolicy --request '{\"question\": \"员工在哪里查看排班？\", \"as_of\": \"2026-12-14\", \"top_k\": 3}' --run-dir var/direct-demo-01"
run malformed "$DEMO call --principal STAFF-A1 --use-case getResidentContext --request '{\"resident_id\": \"RES-A01\", \"role\": \"staff\"}' --run-dir var/direct-demo-01"
run dependency-fault "$DEMO dependency-fault --principal STAFF-A1 --run-dir var/direct-fault-01"
run audit-fault "$DEMO audit-fault --principal STAFF-A1 --request '{\"resident_id\": \"RES-A01\"}' --run-dir var/direct-audit-fault-01"
run unittest-services ".venv/bin/python -m unittest discover -s tests/services -t . -v"
run unittest ".venv/bin/python -m unittest discover -s tests -v"
run w7-smoke "W8_RUN_W7_SMOKE=1 .venv/bin/python -m unittest tests.services.test_w7_smoke -v"
date "+%d/%m/%Y %H:%M %Z" > "$O/time.txt"
mkdir -p "$O/run-dirs"
mv var/direct-demo-01 var/direct-fault-01 var/direct-audit-fault-01 "$O/run-dirs/"
echo "完成：$O"
