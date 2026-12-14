// filemap:start 本步文件图（各步页面共用；仓库内副本 docs/page-build/filemap.js，第 07 步起由 build7.py 嵌入页面）
// 数据在 #filemap-spec（JSON）；全部文字用 textContent 写入，不把文本当 HTML。
(function () {
	"use strict";
	var KINDS = {
		"new": ["本步新增", "k-new"],
		"mod": ["本步修改", "k-mod"],
		"old": ["前几步已有", "k-old"],
		"ro": ["课程开始前就有（只读）", "k-old"],
		"local": ["只在你的电脑上，不提交", "k-local"],
		"later": ["还没有，后续步骤", "k-later"]
	};

	function el(tag, cls, text) {
		var node = document.createElement(tag);
		if (cls) node.className = cls;
		if (text !== undefined && text !== null) node.textContent = text;
		return node;
	}

	// 第 03 步页面：fixtures 各文件的副标题从页面内嵌的 manifest 副本生成，不另写数字。
	function fixtureSubs() {
		var source = document.getElementById("fixtures-data");
		if (!source) return {};
		var manifest = JSON.parse(source.textContent).manifest;
		var subs = {};
		manifest.files.forEach(function (file) {
			subs["fx:" + file.file] = file.purpose + " · " + file.record_count + " 条";
		});
		subs["fx:manifest.json"] = "文件清单 · synthetic=" + manifest.synthetic + "（全是合成数据）";
		return subs;
	}

	function render(root, spec) {
		var subs = spec.fixture_subs ? fixtureSubs() : {};
		var items = {};
		var usedKinds = {};
		var routeButtons = [];
		var info = el("div", "fm-info");
		info.setAttribute("aria-live", "polite");

		if (spec.where) {
			var where = el("p", "fm-where", spec.where.before);
			var link = el("a", null, "W8 全景图");
			link.href = "W8_map.html";
			where.appendChild(link);
			where.appendChild(document.createTextNode(spec.where.after));
			root.appendChild(where);
		}

		var bar = el("div", "fm-bar");
		bar.setAttribute("role", "group");
		bar.setAttribute("aria-label", "按一条线索看");
		bar.appendChild(el("span", "fm-bar-t", "按线索看："));
		root.appendChild(bar);

		var legend = el("ul", "fm-legend");
		legend.setAttribute("aria-label", "图例");
		root.appendChild(legend);

		var board = el("div", "fm-board");
		var template = [];
		spec.columns.forEach(function (column) {
			var col = el("div", "fm-col");
			column.groups.forEach(function (group) {
				var box = el("div", "fm-group");
				if (group.t) box.appendChild(el("p", "fm-q", group.t));
				group.nodes.forEach(function (node) {
					usedKinds[node.kind] = true;
					var button = el("button", "fm-node " + KINDS[node.kind][1]);
					button.type = "button";
					button.setAttribute("aria-pressed", "false");
					var order = el("span", "fm-ord");
					order.hidden = true;
					button.appendChild(order);
					button.appendChild(el("span", "fm-name", node.name));
					button.appendChild(el("span", "fm-sub", subs[node.key] || node.sub));
					button.appendChild(el("span", "fm-kind", KINDS[node.kind][0]));
					button.addEventListener("click", function () { selectNode(node.key); });
					items[node.key] = {node: node, button: button, order: order};
					box.appendChild(button);
				});
				col.appendChild(box);
			});
			board.appendChild(col);
			template.push("minmax(0, 1fr)");
			if (column.arrow) {
				var arrow = el("div", "fm-arrow", "→");
				arrow.setAttribute("aria-hidden", "true");
				board.appendChild(arrow);
				template.push("36px");
			}
		});
		board.style.gridTemplateColumns = template.join(" ");
		root.appendChild(board);
		root.appendChild(info);

		Object.keys(KINDS).forEach(function (kind) {
			if (!usedKinds[kind]) return;
			var entry = el("li");
			entry.appendChild(el("i", KINDS[kind][1]));
			entry.appendChild(document.createTextNode(KINDS[kind][0]));
			legend.appendChild(entry);
		});

		function showRoute(route) {
			info.replaceChildren(el("h4", null, route.label), el("p", null, route.desc));
			info.appendChild(el("p", "fm-hint", "点图中的任意文件，看它的作用。"));
		}

		function selectNode(key) {
			var node = items[key].node;
			Object.keys(items).forEach(function (other) {
				items[other].button.setAttribute("aria-pressed", String(other === key));
			});
			var heading = el("h4", null, node.path || node.name);
			var list = el("dl");
			function row(label, value, asCode) {
				if (!value) return;
				list.appendChild(el("dt", null, label));
				var cell = el("dd");
				cell.appendChild(asCode ? el("code", null, value) : document.createTextNode(value));
				list.appendChild(cell);
			}
			row("状态", KINDS[node.kind][0]);
			row("作用", node.role);
			row("谁会用到", node.who);
			row("怎么运行", node.run, true);
			if (node.href) {
				list.appendChild(el("dt", null, "打开"));
				var cell = el("dd");
				var link = el("a", null, node.href_text || "打开这个文件");
				link.href = node.href;
				cell.appendChild(link);
				list.appendChild(cell);
			}
			info.replaceChildren(heading, list);
			// 图很高时（尤其是手机竖排），解释框可能完全在屏幕外：只在这种情况下滚过去，避免桌面上来回跳。
			var box = info.getBoundingClientRect();
			if (box.top > window.innerHeight || box.bottom < 0) info.scrollIntoView({block: "nearest", behavior: "smooth"});
		}

		function chooseRoute(index) {
			var route = spec.routes[index];
			routeButtons.forEach(function (button, i) { button.setAttribute("aria-pressed", String(i === index)); });
			var positions = {};
			(route.order || []).forEach(function (key, i) {
				(positions[key] = positions[key] || []).push(i + 1);
			});
			Object.keys(items).forEach(function (key) {
				var item = items[key];
				var inRoute = !route.order || positions[key];
				item.button.classList.toggle("fm-dim", !inRoute);
				item.button.setAttribute("aria-pressed", "false");
				item.order.hidden = !(route.order && positions[key]);
				item.order.textContent = positions[key] ? positions[key].join("、") : "";
			});
			showRoute(route);
		}

		spec.routes.forEach(function (route, index) {
			var button = el("button", null, route.label);
			button.type = "button";
			button.addEventListener("click", function () { chooseRoute(index); });
			routeButtons.push(button);
			bar.appendChild(button);
		});
		chooseRoute(0);
	}

	var spec = JSON.parse(document.getElementById("filemap-spec").textContent);
	render(document.getElementById("filemap"), spec);
})();
// filemap:end
