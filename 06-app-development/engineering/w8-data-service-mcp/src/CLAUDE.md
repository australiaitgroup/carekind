# CLAUDE.md — W8 src

> 层级：代码目录 · 路径：`06-app-development/engineering/w8-data-service-mcp/src/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W8 的 src 布局根目录。只放 `carekind_w8` 一个包。

## 本目录特有的规则（在根目录规则之外）
- 这里只放 `carekind_w8` 包；不要建 `rag`、`eval`、`candidates`、`providers` 等顶层包，它们会和 W7 的顶层名字冲突
- 代码规范按 rules/02-code-rules.md（Tab 缩进、函数一般 ≤ 40 行、导出写类型）

## 关键文件
- carekind_w8/ — W8 包

## 不要做
- 不要把 W7 的代码复制到这里

## 相关
- ../docs/scope-and-decisions.md §7
