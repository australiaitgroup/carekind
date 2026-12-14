#!/bin/sh
# 第 10 步网页的取数脚本：在 W8 目录按 README「运行第 10 步」的命令原样运行，保存输出（本机路径换成 <W8>）。
# 输出写进 var/page10-capture/（已被 .gitignore 忽略）；演示生成的运行目录随后移进去，老师的 var/ 保持干净。
# 不加载任何模型（创建 Draft 用固定模板）。用法（在 W8 目录）：sh docs/page-build/capture10.sh
set -u
W8="$(pwd)"
O="$W8/var/page10-capture"
DEMO=".venv/bin/python -m carekind_w8.cli.draft_demo"
for d in "$O" var/draft-demo-01 var/draft-fault-01 var/draft-fault-02; do
	[ -e "$d" ] && { echo "已存在，停止以免覆盖：$d"; exit 1; }
done
mkdir -p "$O"
A01='{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}'
# 第二个参数是 README 里的命令原文（带引号）；用 eval 原样运行，页面显示的就是这一行
run() { name=$1; command=$2; { echo "\$ $command"; eval "$command" 2>&1; echo "[退出码 $?]"; } | sed "s#$W8#<W8>#g" > "$O/$name.txt"; }
run create "$DEMO create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '$A01'"
run show "$DEMO show --run-dir var/draft-demo-01"
run replay "$DEMO create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '$A01'"
run conflict "$DEMO create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '{\"resident_id\": \"RES-A02\", \"task_id\": \"TASK-A02\", \"transcript_id\": \"TR-A02\", \"expected_transcript_version\": 1, \"idempotency_key\": \"idem-A1-TR-A01-0001\"}'"
run unconfirmed "$DEMO create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '{\"resident_id\": \"RES-A02\", \"task_id\": \"TASK-A02\", \"transcript_id\": \"TR-A02\", \"expected_transcript_version\": 1, \"idempotency_key\": \"idem-A1-TR-A02-0001\"}'"
run reconfirm "$DEMO create --principal STAFF-A2 --run-dir var/draft-demo-01 --request '{\"resident_id\": \"RES-A03\", \"task_id\": \"TASK-A03\", \"transcript_id\": \"TR-A03\", \"expected_transcript_version\": 2, \"idempotency_key\": \"idem-A2-TR-A03-v2\"}'"
run old-version "$DEMO create --principal STAFF-A2 --run-dir var/draft-demo-01 --request '{\"resident_id\": \"RES-A03\", \"task_id\": \"TASK-A03\", \"transcript_id\": \"TR-A03\", \"expected_transcript_version\": 1, \"idempotency_key\": \"idem-A2-TR-A03-v1\"}'"
run other-staff "$DEMO create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '{\"resident_id\": \"RES-A03\", \"task_id\": \"TASK-A03\", \"transcript_id\": \"TR-A03\", \"expected_transcript_version\": 2, \"idempotency_key\": \"idem-A1-TR-A03-0001\"}'"
run family "$DEMO create --principal FAMILY-A01 --run-dir var/draft-demo-01 --request '$A01'"
run show-final "$DEMO show --run-dir var/draft-demo-01"
run fault-success-audit "$DEMO fault --point add_success_audit --principal STAFF-A1 --run-dir var/draft-fault-01 --request '$A01'"
run fault-add-draft "$DEMO fault --point add_draft --principal STAFF-A1 --run-dir var/draft-fault-02 --request '$A01'"
run unittest-drafts ".venv/bin/python -m unittest discover -s tests/drafts -t . -v"
run unittest ".venv/bin/python -m unittest discover -s tests -v"
date "+%d/%m/%Y %H:%M %Z" > "$O/time.txt"
mkdir -p "$O/run-dirs"
mv var/draft-demo-01 var/draft-fault-01 var/draft-fault-02 "$O/run-dirs/"
echo "完成：$O"
