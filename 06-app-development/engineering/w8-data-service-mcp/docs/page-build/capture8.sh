#!/bin/sh
# 第 08 步网页的取数脚本：在 W8 目录按 README「运行第 08 步」的命令原样运行，保存输出（本机路径换成 <W8>）。
# 输出写进 var/page8-capture/（已被 .gitignore 忽略）；演示生成的运行目录随后移进去，老师的 var/ 保持干净。
# 不加载向量模型、不检索、不调用生成式模型。用法（在 W8 目录）：sh docs/page-build/capture8.sh
set -u
W8="$(pwd)"
O="$W8/var/page8-capture"
PY=.venv/bin/python
DEMO="$PY -m carekind_w8.cli.access_demo"
for d in "$O" var/access-demo-01 var/access-fault-01 var/access-fault-02; do
	[ -e "$d" ] && { echo "已存在，停止以免覆盖：$d"; exit 1; }
done
mkdir -p "$O"
run() { name=$1; shift; { echo "\$ $*"; "$@" 2>&1; echo "[退出码 $?]"; } | sed "s#$W8#<W8>#g" > "$O/$name.txt"; }
run identity-a1 $DEMO identity --principal STAFF-A1
run identity-a2 $DEMO identity --principal STAFF-A2
run identity-family $DEMO identity --principal FAMILY-A01
run check-a01 $DEMO check --principal STAFF-A1 --id RES-A01 --run-dir var/access-demo-01
run check-a03 $DEMO check --principal STAFF-A1 --id RES-A03 --run-dir var/access-demo-01
run check-a99 $DEMO check --principal STAFF-A1 --id RES-A99 --run-dir var/access-demo-01
run check-family $DEMO check --principal FAMILY-A01 --id RES-A01 --run-dir var/access-demo-01
run check-task $DEMO check --principal STAFF-A1 --resource task --id TASK-A03 --run-dir var/access-demo-01
run policy-role $DEMO policy-role --principal FAMILY-A01
run fault-allowed $DEMO audit-fault --principal STAFF-A1 --id RES-A01 --run-dir var/access-fault-01
run fault-denied $DEMO audit-fault --principal STAFF-A1 --id RES-A03 --run-dir var/access-fault-02
run transcripts $DEMO transcripts
run unknown $DEMO identity --principal STAFF-Z9
$PY -m unittest discover -s tests/access -t . -v > "$O/unittest-access.txt" 2>&1; echo "[退出码 $?]" >> "$O/unittest-access.txt"
$PY -m unittest discover -s tests -v > "$O/unittest.txt" 2>&1; echo "[退出码 $?]" >> "$O/unittest.txt"
date "+%d/%m/%Y %H:%M %Z" > "$O/time.txt"
mkdir -p "$O/run-dirs"
mv var/access-demo-01 var/access-fault-01 var/access-fault-02 "$O/run-dirs/"
echo "完成：$O"
