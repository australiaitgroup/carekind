"use strict";
// 第 07 步页面：所有内容来自 #page-data（build7.py 从实际运行输出生成），一律用 textContent 写入。
const PAGE = JSON.parse(document.getElementById("page-data").textContent);

function el(tag, attrs, children) {
	const node = document.createElement(tag);
	for (const [key, value] of Object.entries(attrs || {})) {
		if (key === "text") node.textContent = value;
		else node.setAttribute(key, value);
	}
	for (const child of children || []) node.append(child);
	return node;
}
function code(text) { return el("code", {text}); }
function byId(id) { return document.getElementById(id); }
function fillList(id, items) { byId(id).replaceChildren(...items.map((text) => el("li", {text}))); }
function pressOnly(buttons, active) {
	for (const button of buttons) button.setAttribute("aria-pressed", String(button === active));
}
function toggleGroup(selector, onPick) {
	const buttons = [...document.querySelectorAll(selector)];
	for (const button of buttons) button.addEventListener("click", () => { pressOnly(buttons, button); onPick(button); });
}
function copyButton(text) {
	const button = el("button", {type: "button", class: "copy", text: "复制"});
	button.addEventListener("click", () => {
		navigator.clipboard.writeText(text).then(() => { button.textContent = "已复制"; button.classList.add("done"); },
			() => { button.textContent = "请手动复制"; });
	});
	return button;
}
function cmdLine(text) { return el("div", {class: "cmdline"}, [code(text), copyButton(text)]); }
function label(kind, text) { return el("span", {class: "s7-label " + kind, text}); }

byId("snap-text").textContent = PAGE.snapshot;
byId("browser-note").textContent = PAGE.browser_note;

// ---- 1 词 ----
for (const [word, en, like, here] of PAGE.words) {
	byId("word-list").append(el("div", {class: "word"}, [
		el("h3", {}, [document.createTextNode(word + " "), el("span", {class: "en", text: en})]),
		el("p", {class: "like", text: "像：" + like}), el("p", {class: "here", text: "本课：" + here})]));
}

// ---- 3 准备好的结果 vs 真实检索 ----
function showImpl(key) {
	const impl = PAGE.impl[key];
	byId("impl-title").textContent = impl.title;
	byId("impl-flow").replaceChildren(...impl.flow.map(([kind, text]) => el("li", {class: kind}, [
		el("span", {class: "s6-tag" + (kind === "diff" ? " diff" : ""), text: kind === "diff" ? "不同" : "相同"}), document.createTextNode(text)])));
	byId("impl-out-title").replaceChildren(label(impl.label_kind, impl.label), document.createTextNode(impl.out_title));
	byId("impl-out").textContent = impl.out;
	byId("impl-out-note").textContent = impl.note;
}
toggleGroup(".impl-btn", (button) => showImpl(button.dataset.impl));
showImpl("real");

// ---- 4 一次检索 ----
let walkRole = "family";
let walkIndex = 0;
function drawWalk() {
	const step = PAGE.walk.steps[walkIndex];
	const role = PAGE.walk.roles[walkRole];
	byId("walk-title").textContent = step.title;
	byId("walk-text").textContent = step.text.replaceAll("{role}", walkRole).replaceAll("{kept}", String(role.kept)).replaceAll("{returned}", String(role.returned));
	const vector = byId("walk-vector");
	vector.hidden = !step.vector;
	vector.textContent = step.vector ? PAGE.walk.vector_text : "";
	byId("walk-col").textContent = step.column;
	const rows = PAGE.walk.chunks.map((chunk) => {
		const decision = role.decisions[chunk.chunk_id];
		const match = role.matches[chunk.chunk_id];
		let cls = "";
		let cell = "—";
		if (step.mode === "filter" || step.mode === "rank") {
			cls = decision.keep ? "keep" : "drop";
			cell = decision.keep ? "保留" : "排除：" + decision.why;
		}
		if (step.mode === "rank" && decision.keep) {
			cls = match ? "top" : "keep";
			cell = match ? `第 ${match.rank} 名 · ${match.score.toFixed(4)}` : "保留，但没进前 3（分数不对外）";
		}
		if (step.mode === "convert") {
			cls = match ? "top" : "drop";
			cell = match ? `hits[${match.rank - 1}]：rank ${match.rank}、relevance_score ${match.score.toFixed(4)}、出处、未验证` : "不出现在结果里（连编号也不出现）";
		}
		return el("tr", {class: cls}, [el("td", {}, [code(chunk.chunk_id)]), el("td", {text: chunk.allowed_roles.join("、")}),
			el("td", {text: chunk.status}), el("td", {text: chunk.effective_date ?? "未声明"}), el("td", {class: "score", text: cell})]);
	});
	byId("walk-rows").replaceChildren(...rows);
	byId("walk-prev").disabled = walkIndex === 0;
	byId("walk-next").disabled = walkIndex === PAGE.walk.steps.length - 1;
	byId("walk-pos").textContent = `第 ${walkIndex + 1} / ${PAGE.walk.steps.length} 步`;
}
byId("walk-prev").addEventListener("click", () => { walkIndex = Math.max(0, walkIndex - 1); drawWalk(); });
byId("walk-next").addEventListener("click", () => { walkIndex = Math.min(PAGE.walk.steps.length - 1, walkIndex + 1); drawWalk(); });
toggleGroup(".role-btn", (button) => { walkRole = button.dataset.role; drawWalk(); });
drawWalk();
byId("code-filter").textContent = PAGE.code.filter;

// ---- 5 转换 ----
function showConvert(role) {
	const view = PAGE.convert[role];
	byId("conv-w7").textContent = view.w7;
	byId("conv-w8").textContent = view.w8;
	fillList("conv-w7-notes", view.w7_notes);
	fillList("conv-w8-notes", view.w8_notes);
}
toggleGroup(".conv-btn", (button) => showConvert(button.dataset.role));
showConvert("staff");
for (const [w7, w8, how] of PAGE.conv_rows) {
	byId("conv-rows").append(el("tr", {}, [el("td", {}, [code(w7)]), el("td", {}, [code(w8)]), el("td", {text: how})]));
}
byId("code-convert").textContent = PAGE.code.convert;
byId("code-search").textContent = PAGE.code.search;
byId("code-loader").textContent = PAGE.code.loader;
fillList("life-list", PAGE.lifecycle);

// ---- 6 原文 ----
function showSource(index) {
	const hit = PAGE.source.hits[index];
	const text = PAGE.source.corpus;
	byId("source-text").replaceChildren(document.createTextNode(text.slice(0, hit.start)),
		el("mark", {text: text.slice(hit.start, hit.end)}), document.createTextNode(text.slice(hit.end)));
	fillList("source-facts", [
		`打开：${PAGE.source.path_display}（W7 目录里的政策原文，合成教学资料）`,
		`字符范围：第 ${hit.start} 到 ${hit.end} 个字符（Python 字符串下标，左闭右开）`,
		`出处：${hit.document}`,
		`片段正文与原文这一段比较：${hit.same ? "一字不差" : "不一致"}`,
	]);
}
PAGE.source.hits.forEach((hit, index) => {
	const button = el("button", {type: "button", class: "src-btn", "aria-pressed": String(index === 0), text: `#${hit.rank} ${hit.chunk_id}`});
	byId("source-buttons").append(button);
});
toggleGroup(".src-btn", (button) => showSource([...document.querySelectorAll(".src-btn")].indexOf(button)));
showSource(0);
byId("source-note").textContent = PAGE.source.note;

// ---- 7 三个误解 ----
fillList("mis-date", PAGE.mis.date);
fillList("mis-score", PAGE.mis.score);
fillList("mis-empty", PAGE.mis.empty);
byId("mis-roster").textContent = PAGE.mis.roster_out;
byId("mis-fault").textContent = PAGE.mis.fault_out;

// ---- 8 测试和对照 ----
for (const [item, result] of PAGE.compare_rows) {
	byId("cmp-rows").append(el("tr", {}, [el("td", {text: item}), el("td", {text: result})]));
}
for (const row of PAGE.test_rows) {
	const status = row.skipped ? `${row.count - row.skipped} 项通过，${row.skipped} 项按设计跳过` : "全部通过";
	byId("test-rows").append(el("tr", {}, [el("td", {}, [code(row.name)]), el("td", {text: row.what}),
		el("td", {text: String(row.count)}), el("td", {}, [el("span", {class: "status s-pass", text: status})])]));
}
byId("skip-text").textContent = PAGE.skip_text;
byId("mutation-text").textContent = `课程维护人故意改坏连接模块 ${PAGE.mutations.length} 处（${PAGE.mutations.join("；")}），每一处都让测试失败，改完都恢复了原文件。`;

// ---- 9 演示 ----
(function drawDemos() {
	for (const [part, meaning] of PAGE.demo_parts) {
		byId("demo-parts").append(el("tr", {}, [el("td", {}, [code(part)]), el("td", {text: meaning})]));
	}
	const list = byId("demo-list");
	list.append(el("div", {class: "s6-demo"}, [el("h3", {text: "先进入 W8 目录（从仓库根目录）"}), cmdLine(PAGE.demo_cd)]));
	for (const demo of PAGE.demos) {
		const box = el("div", {class: "s6-demo"}, [el("h3", {}, [label(demo.label_kind, demo.label), document.createTextNode(demo.title)])]);
		box.append(el("p", {class: "s7-goal"}, [el("strong", {text: "这个演示要说明："}), document.createTextNode(demo.goal)]));
		demo.cmds.forEach((cmd, index) => {
			box.append(cmdLine(cmd));
			box.append(el("p", {class: "s7-does"}, [el("strong", {text: "这条命令做什么："}), document.createTextNode(demo.does[index])]));
		});
		box.append(el("p", {class: "muted", text: "看哪里：" + demo.look}));
		for (const output of demo.outs) box.append(el("pre", {class: "s6-out", text: output}));
		const judge = el("div", {class: "s6-ok s7-judge"}, [el("strong", {text: "怎样判断（逐条对照输出）"})]);
		const items = el("ol", {});
		for (const [see, means] of demo.checks) {
			items.append(el("li", {}, [el("span", {class: "see", text: "应该看到：" + see}), el("span", {class: "means", text: "说明：" + means})]));
		}
		judge.append(items, el("p", {class: "ifnot", text: "如果不一样：" + demo.if_not}));
		box.append(judge);
		list.append(box);
	}
})();

// ---- 10 范围 ----
fillList("done-list", PAGE.done);
fillList("unverified-list", PAGE.unverified);
fillList("limit-list", PAGE.limits);
fillList("later-list", PAGE.later);

// ---- 11 文件 ----
for (const [path, what, who] of PAGE.files) {
	byId("file-rows").append(el("tr", {}, [el("td", {}, [code(path)]), el("td", {text: what}), el("td", {text: who})]));
}
