#!/bin/sh
# 第 07 步网页的取数脚本：在 W8 目录按 README「运行第 07 步」的命令原样运行，保存输出（本机路径换成 <W8>）。
# 输出写进 var/page7-capture/（已被 .gitignore 忽略）；演示生成的运行目录随后移进去，老师的 var/ 保持干净。
# 会加载本机缓存的向量模型（离线模式），不下载、不调用生成式模型。用法（在 W8 目录）：sh docs/page-build/capture7.sh
set -u
W8="$(pwd)"
O="$W8/var/page7-capture"
PY=.venv/bin/python
DEMO="$PY -m carekind_w8.cli.policy_demo"
for d in "$O" var/policy-compare-01 var/policy-compare-02 var/policy-fault-01; do
	[ -e "$d" ] && { echo "已存在，停止以免覆盖：$d"; exit 1; }
done
mkdir -p "$O"
run() { name=$1; shift; { echo "\$ $*"; "$@" 2>&1; echo "[退出码 $?]"; } | sed "s#$W8#<W8>#g" > "$O/$name.txt"; }
run search-family $DEMO search --role family --as-of 2026-12-14
run search-staff $DEMO search --role staff --as-of 2026-12-14
run repeat $DEMO repeat --as-of 2026-12-14 --times 4
run compare $DEMO compare --as-of 2026-12-14 --run-dir var/policy-compare-01
run compare-again $DEMO compare --as-of 2026-12-14 --run-dir var/policy-compare-01
# 换一个工作目录启动（与 README 的写法一致）
{ echo '$ (cd /tmp && "$W8/.venv/bin/python" -m carekind_w8.cli.policy_demo compare --as-of 2026-12-14 --run-dir "$W8/var/policy-compare-02")'
	(cd /tmp && "$W8/.venv/bin/python" -m carekind_w8.cli.policy_demo compare --as-of 2026-12-14 --run-dir "$W8/var/policy-compare-02" 2>&1; echo "[退出码 $?]")
} | sed "s#$W8#<W8>#g" > "$O/compare-other-cwd.txt"
run fault $DEMO fault --as-of 2026-12-14 --run-dir var/policy-fault-01
run roster-staff $DEMO search --role staff --as-of 2026-12-14 --question "员工在哪里查看排班？" --top-k 5
run roster-family $DEMO search --role family --as-of 2026-12-14 --question "员工在哪里查看排班？" --top-k 5
# 模型缺失：HF_HOME 指向一个空目录（离线模式下不会下载）
EMPTY_HF="$(mktemp -d)"
{ echo '$ HF_HOME=<空目录> .venv/bin/python -m carekind_w8.cli.policy_demo search --role family --as-of 2026-12-14'
	HF_HOME="$EMPTY_HF" $DEMO search --role family --as-of 2026-12-14 2>&1; echo "[退出码 $?]"
	echo "空目录里的文件数：$(find "$EMPTY_HF" -type f | wc -l | tr -d ' ')"
} | sed "s#$W8#<W8>#g" > "$O/model-missing.txt"
rm -rf "$EMPTY_HF"
$PY -B docs/page-build/capture_raw7.py > "$O/raw-w7.json"
$PY -m unittest discover -s tests -v > "$O/unittest.txt" 2>&1; echo "[退出码 $?]" >> "$O/unittest.txt"
$PY docs/page-build/mutate7.py > "$O/mutate.txt"
date "+%d/%m/%Y %H:%M %Z" > "$O/time.txt"
mkdir -p "$O/run-dirs"
mv var/policy-compare-01 var/policy-compare-02 var/policy-fault-01 "$O/run-dirs/"
echo "完成：$O"
