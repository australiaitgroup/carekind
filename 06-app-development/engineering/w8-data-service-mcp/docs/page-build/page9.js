"use strict";
// 第 09 步页面：所有内容来自 #page-data（build9.py 从实际运行输出、read-services.md 和源码生成），一律用 textContent 写入。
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

// ---- 2 调用链 ----
for (const [title, text] of PAGE.chain) {
	byId("flow-chain").append(el("div", {class: "stage"}, [el("strong", {text: title}), el("span", {text})]));
}
byId("readonly").textContent = PAGE.readonly;
fillRows("role-rows", PAGE.roles);
byId("chain-out").textContent = PAGE.chain_out;

// ---- 3 关系和代码 ----
fillRows("relation-rows", PAGE.relations);
byId("code-wiring").textContent = PAGE.code_wiring;
byId("code-run-audited").textContent = PAGE.code_run_audited;
byId("why-extend").textContent = "为什么扩展 run_audited_read，不另写一套：" + PAGE.why_extend;

// ---- 4 三个 service ----
(function drawServices() {
	const buttons = [];
	function show(index) {
		const service = PAGE.services[index];
		buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
		byId("stage-rows").replaceChildren(...service.stages.map(([stage, text]) =>
			el("tr", {}, [el("th", {scope: "row", text: stage}), el("td", {text})])));
		byId("service-file").textContent = service.file;
		byId("service-code").textContent = service.code;
		byId("service-outs").replaceChildren(el("h3", {text: "实际输出（课堂演示里的同一次运行）"}),
			...service.outs.map((text) => el("pre", {class: "s6-out", text})));
	}
	PAGE.services.forEach((service, index) => {
		const button = el("button", {type: "button", class: "service-btn", "data-key": service.name, "aria-pressed": "false", text: service.name});
		button.addEventListener("click", () => show(index));
		buttons.push(button);
		byId("service-buttons").append(button);
	});
	show(0);
})();

// ---- 5 测试 ----
for (const [file, what, count, uses] of PAGE.tests) {
	byId("test-rows").append(el("tr", {}, [el("td", {}, [code(file)]), el("td", {text: what}), el("td", {text: count}), el("td", {text: uses})]));
}
byId("test-total").textContent = PAGE.test_total;

// ---- 6 演示 ----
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

// ---- 7 范围 ----
fillList("done-list", PAGE.done);
fillList("unverified-list", PAGE.unverified);
fillList("later-list", PAGE.later);

// ---- 8 文件 ----
for (const [path, what] of PAGE.files) {
	byId("file-rows").append(el("tr", {}, [el("td", {}, [code(path)]), el("td", {text: what})]));
}
