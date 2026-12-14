"use strict";
// 第 08 步页面：所有内容来自 #page-data（build8.py 从实际运行输出、fixtures 和源码生成），一律用 textContent 写入。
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
function fillRows(id, rows) {
	byId(id).replaceChildren(...rows.map((row) => el("tr", {}, row.map((cell) => el("td", {text: cell})))));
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
function label(kind, text) { return el("span", {class: "s8-label " + kind, text}); }

byId("snap-text").textContent = PAGE.snapshot;
byId("browser-note").textContent = PAGE.browser_note;

// ---- 1 词 ----
for (const [word, en, like, here] of PAGE.words) {
	byId("word-list").append(el("div", {class: "word"}, [
		el("h3", {}, [document.createTextNode(word + " "), el("span", {class: "en", text: en})]),
		el("p", {class: "like", text: "像：" + like}), el("p", {class: "here", text: "本课：" + here})]));
}

// ---- 2 流程 ----
PAGE.flow.chain.forEach(([title, text, kind], index) => {
	if (index > 0) byId("flow-chain").append(el("span", {class: "arrow", "aria-hidden": "true", text: "→"}));
	byId("flow-chain").append(el("div", {class: "box " + kind}, [el("strong", {text: title}), document.createTextNode(text)]));
});
byId("flow-before").textContent = PAGE.flow.before;
byId("flow-before-note").textContent = PAGE.flow.before_note;
byId("flow-after").textContent = PAGE.flow.after;
byId("flow-after-note").textContent = PAGE.flow.after_note;

// ---- 3 范围 ----
(function drawScope() {
	const buttons = [];
	function show(key) {
		const view = PAGE.scope.people[key];
		for (const button of buttons) button.setAttribute("aria-pressed", String(button.dataset.key === key));
		byId("scope-principal").textContent = view.principal;
		byId("scope-shift").textContent = view.shift;
		byId("scope-steps").replaceChildren(...view.steps.map(([text, from]) =>
			el("li", {}, [document.createTextNode(text), el("span", {class: "from", text: "依据：" + from})])));
		byId("scope-result").textContent = view.result;
		byId("scope-result").className = "s8-result" + (view.has_scope ? "" : " none");
	}
	for (const key of Object.keys(PAGE.scope.people)) {
		const button = el("button", {type: "button", class: "scope-btn", "data-key": key, "aria-pressed": "false", text: key});
		button.addEventListener("click", () => show(key));
		buttons.push(button);
		byId("scope-buttons").append(button);
	}
	show(Object.keys(PAGE.scope.people)[0]);
	byId("code-identity").textContent = PAGE.scope.code;
	fillList("scope-broken", PAGE.scope.broken);
})();

// ---- 4 矩阵 ----
fillRows("matrix-rows", PAGE.matrix);
byId("layer-rows").replaceChildren(...PAGE.layers.map(([head, first, second]) =>
	el("tr", {}, [el("th", {scope: "row", text: head}), el("td", {text: first}), el("td", {text: second})])));
byId("out-a03").textContent = PAGE.outs.a03;
byId("out-a99").textContent = PAGE.outs.a99;
byId("out-family").textContent = PAGE.outs.family;
byId("same-check").textContent = PAGE.same_check;
byId("policy-note").textContent = PAGE.policy_note;

// ---- 5 确认 ----
fillList("confirm-order", PAGE.confirm.order);
fillRows("state-rows", PAGE.confirm.states);
byId("confirm-why").textContent = PAGE.confirm.why;
byId("confirm-limit").textContent = PAGE.confirm.limit;

// ---- 6 审计 ----
fillList("three-things", PAGE.audit.three);
fillRows("outcome-rows", PAGE.audit.outcomes);
byId("audit-fields").textContent = PAGE.audit.fields;
fillRows("fail-rows", PAGE.audit.failures);
byId("out-fault-allowed").textContent = PAGE.outs.fault_allowed;
byId("out-fault-denied").textContent = PAGE.outs.fault_denied;

// ---- 7 测试 ----
for (const [file, what, count] of PAGE.tests) {
	byId("test-rows").append(el("tr", {}, [el("td", {}, [code(file)]), el("td", {text: what}), el("td", {text: String(count)}),
		el("td", {}, [el("span", {class: "status s-pass", text: "通过"})])]));
}
byId("test-total").textContent = PAGE.test_total;

// ---- 8 演示 ----
(function drawDemos() {
	for (const [part, meaning] of PAGE.demo_parts) {
		byId("demo-parts").append(el("tr", {}, [el("td", {}, [code(part)]), el("td", {text: meaning})]));
	}
	const list = byId("demo-list");
	list.append(el("div", {class: "s6-demo"}, [el("h3", {text: "先进入 W8 目录（从仓库根目录）"}), cmdLine(PAGE.demo_cd)]));
	for (const demo of PAGE.demos) {
		const box = el("div", {class: "s6-demo"}, [el("h3", {}, [label(demo.label_kind, demo.label), document.createTextNode(demo.title)])]);
		box.append(el("p", {class: "s8-goal"}, [el("strong", {text: "这个演示要说明："}), document.createTextNode(demo.goal)]));
		demo.cmds.forEach((cmd, index) => {
			box.append(cmdLine(cmd));
			box.append(el("p", {class: "s8-does"}, [el("strong", {text: "这条命令做什么："}), document.createTextNode(demo.does[index])]));
		});
		box.append(el("p", {class: "muted", text: "看哪里：" + demo.look}));
		for (const output of demo.outs) box.append(el("pre", {class: "s6-out", text: output}));
		const judge = el("div", {class: "s6-ok s8-judge"}, [el("strong", {text: "怎样判断（逐条对照输出）"})]);
		const items = el("ol", {});
		for (const [see, means] of demo.checks) {
			items.append(el("li", {}, [el("span", {class: "see", text: "应该看到：" + see}), el("span", {class: "means", text: "说明：" + means})]));
		}
		judge.append(items, el("p", {class: "ifnot", text: "如果不一样：" + demo.if_not}));
		box.append(judge);
		list.append(box);
	}
})();

// ---- 9 范围 ----
fillList("done-list", PAGE.done);
fillList("later9-list", PAGE.later9);
fillList("later10-list", PAGE.later10);
fillList("limit-list", PAGE.limits);

// ---- 10 文件 ----
for (const [path, what, who] of PAGE.files) {
	byId("file-rows").append(el("tr", {}, [el("td", {}, [code(path)]), el("td", {text: what}), el("td", {text: who})]));
}
