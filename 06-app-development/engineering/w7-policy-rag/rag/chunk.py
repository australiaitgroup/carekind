"""第 10 步：把 corpus/ 的 Markdown 政策切成带元数据的 chunk，写成 JSONL。

规则见 rag/chunk_config.v2.json：每个正文段落单独成块，超过 max_chars 个字符再按字符数切；
标题行不成块，只决定章节。每块的 text 都等于原文件[start_char:end_char]。
不做向量化、索引、检索或模型调用。在课程目录运行：
	python3 -m rag.chunk --corpus corpus --out artifacts/chunks.v2.jsonl
"""

import argparse
import hashlib
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterator, Optional

COURSE_DIR: Path = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG: Path = COURSE_DIR / "rag" / "chunk_config.v2.json"
REQUIRED_METADATA: tuple[str, ...] = ("document_id", "version", "status", "allowed_roles")
# 目录说明文件不是政策，跳过；其余 .md 都必须是带 front matter 的政策，缺了就报错而不是悄悄跳过
NON_POLICY_FILES: frozenset[str] = frozenset({"README.md", "CLAUDE.md", "AGENTS.md"})
HEADING_PATTERN = re.compile(r"(#{1,6})\s+(\S.*)")
FRONT_MATTER_START: str = "---\n"
FRONT_MATTER_END: str = "\n---\n"


@dataclass(frozen=True)
class ChunkConfig:
	config_version: str
	unit: str
	split_rule: str
	max_chars: int


@dataclass(frozen=True)
class Chunk:
	chunk_id: str
	text: str
	path: str
	document_id: str
	version: str
	section_id: str
	section_title: Optional[str]
	start_char: int
	end_char: int
	status: str
	allowed_roles: list[str]
	effective_date: Optional[str]


def load_config(path: Path, max_chars_override: Optional[int]) -> ChunkConfig:
	raw = json.loads(path.read_text(encoding="utf-8"))
	if raw.get("unit") != "characters" or raw.get("split_rule") != "paragraph_then_chars":
		raise SystemExit(f"不支持的切分配置（需要 unit=characters、split_rule=paragraph_then_chars）：{path}")
	max_chars = raw["max_chars"] if max_chars_override is None else max_chars_override
	if not isinstance(max_chars, int) or max_chars <= 0:
		raise SystemExit(f"max_chars 必须是正整数：{max_chars!r}")
	return ChunkConfig(raw["config_version"], raw["unit"], raw["split_rule"], max_chars)


def parse_front_matter(text: str, label: str) -> tuple[dict[str, str], int]:
	"""返回 front matter 字段和正文在原文件中的起始下标。"""
	if not text.startswith(FRONT_MATTER_START):
		raise ValueError(f"{label}：缺少 YAML front matter")
	end = text.find(FRONT_MATTER_END, len(FRONT_MATTER_START) - 1)
	if end == -1:
		raise ValueError(f"{label}：front matter 没有结束标记 ---")
	metadata = {}
	for line in text[len(FRONT_MATTER_START):end].splitlines():
		key, separator, value = line.partition(":")
		if not separator:
			raise ValueError(f"{label}：front matter 行格式不对：{line!r}")
		metadata[key.strip()] = value.strip().strip('"')
	missing = [name for name in REQUIRED_METADATA if not metadata.get(name)]
	if missing:
		raise ValueError(f"{label}：front matter 缺少 {', '.join(missing)}")
	return metadata, end + len(FRONT_MATTER_END)


def parse_roles(value: str, label: str) -> list[str]:
	if not (value.startswith("[") and value.endswith("]")):
		raise ValueError(f"{label}：allowed_roles 应该是 [a, b] 形式：{value!r}")
	return [role.strip() for role in value[1:-1].split(",") if role.strip()]


def iter_lines(text: str, start: int) -> Iterator[tuple[int, int]]:
	"""逐行给出 (行首下标, 行尾下标)，行尾不含换行符。"""
	position = start
	while position < len(text):
		newline = text.find("\n", position)
		line_end = len(text) if newline == -1 else newline
		yield position, line_end
		position = line_end + 1


def split_blocks(text: str, body_start: int) -> Iterator[tuple[str, int, int]]:
	"""把正文分成 ("heading" | "paragraph", 开始, 结束)；段落是连续的非空行。"""
	paragraph_start, paragraph_end = None, None
	for line_start, line_end in iter_lines(text, body_start):
		line = text[line_start:line_end]
		is_heading = HEADING_PATTERN.fullmatch(line.strip()) is not None
		if (not line.strip() or is_heading) and paragraph_start is not None:
			yield "paragraph", paragraph_start, paragraph_end
			paragraph_start = None
		if is_heading:
			yield "heading", line_start, line_end
		elif line.strip():
			paragraph_start = line_start if paragraph_start is None else paragraph_start
			paragraph_end = line_end
	if paragraph_start is not None:
		yield "paragraph", paragraph_start, paragraph_end


def split_by_chars(text: str, start: int, end: int, max_chars: int) -> list[tuple[int, int]]:
	pieces = [(piece_start, min(piece_start + max_chars, end)) for piece_start in range(start, end, max_chars)]
	return [(piece_start, piece_end) for piece_start, piece_end in pieces if text[piece_start:piece_end].strip()]


def chunk_file(path: Path, label: str, config: ChunkConfig) -> list[Chunk]:
	# 按原始字节解码，不做换行转换，保证下标就是原文件字符串里的位置
	text = path.read_bytes().decode("utf-8")
	metadata, body_start = parse_front_matter(text, label)
	roles = parse_roles(metadata["allowed_roles"], label)
	section_number, section_title, chunks = 0, None, []
	for kind, start, end in split_blocks(text, body_start):
		if kind == "heading":
			section_number += 1
			section_title = HEADING_PATTERN.fullmatch(text[start:end].strip()).group(2)
			continue
		for piece_start, piece_end in split_by_chars(text, start, end, config.max_chars):
			section_id = f"sec-{section_number:02d}"
			chunks.append(Chunk(
				chunk_id=f"{metadata['document_id']}@{metadata['version']}:{section_id}:{len(chunks):03d}",
				text=text[piece_start:piece_end],
				path=label,
				document_id=metadata["document_id"],
				version=metadata["version"],
				section_id=section_id,
				section_title=section_title,
				start_char=piece_start,
				end_char=piece_end,
				status=metadata["status"],
				allowed_roles=roles,
				# 原文没有声明就填 null，不拿 Last reviewed 之类的信息推断
				effective_date=metadata.get("effective_date") or None,
			))
	return chunks


def display_path(path: Path) -> str:
	resolved = path.resolve()
	return (resolved.relative_to(COURSE_DIR) if resolved.is_relative_to(COURSE_DIR) else resolved).as_posix()


def chunk_corpus(corpus_dir: Path, config: ChunkConfig) -> dict[str, list[Chunk]]:
	"""按文件路径排序切块，返回 {文件路径: 该文件的 chunk}；切出 0 块的文件也保留，方便报告。"""
	policy_files = sorted(path for path in corpus_dir.glob("*.md") if path.name not in NON_POLICY_FILES)
	if not policy_files:
		raise SystemExit(f"语料目录里没有政策文件：{corpus_dir}")
	chunks_by_file = {display_path(path): chunk_file(path, display_path(path), config) for path in policy_files}
	# chunk_id 由 document_id@version 加章节和序号组成，同一文档版本出现在两个文件里就会撞号
	id_counts = Counter(chunk.chunk_id for chunks in chunks_by_file.values() for chunk in chunks)
	duplicates = sorted(chunk_id for chunk_id, count in id_counts.items() if count > 1)
	if duplicates:
		raise SystemExit(f"chunk_id 重复（可能有两个文件声明了相同的 document_id 和 version）：{', '.join(duplicates)}")
	return chunks_by_file


def sha256_of(path: Path) -> str:
	return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(config_path: Path, config: ChunkConfig, chunks_by_file: dict[str, list[Chunk]],
		out_path: Path, chunks_jsonl: str) -> dict:
	inputs = [
		{
			"path": path,
			"sha256": sha256_of(COURSE_DIR / path),
			"chunks": len(chunks),
			"effective_date": "null（原文未声明）" if any(c.effective_date is None for c in chunks) else "已声明",
		}
		for path, chunks in chunks_by_file.items()
	]
	return {
		"parameters": asdict(config),
		"config": {"path": display_path(config_path), "sha256": sha256_of(config_path)},
		"chunker": {"path": display_path(Path(__file__)), "sha256": sha256_of(Path(__file__))},
		"inputs": inputs,
		"output": {
			"path": display_path(out_path),
			"sha256": hashlib.sha256(chunks_jsonl.encode("utf-8")).hexdigest(),
			"total_chunks": sum(entry["chunks"] for entry in inputs),
		},
	}


def write_new(path: Path, content: str) -> None:
	# 模式 "x"：输出已存在就报错，不覆盖之前生成的产物
	with path.open("x", encoding="utf-8") as file:
		file.write(content)


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="把政策 Markdown 切成带元数据的 chunk（JSONL）")
	parser.add_argument("--corpus", default="corpus", help="政策目录，默认 corpus")
	parser.add_argument("--out", required=True, help="输出 JSONL 路径；同名 .manifest.json 记录参数、哈希和块数")
	parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="切分配置，默认 rag/chunk_config.v2.json")
	parser.add_argument("--max-chars", type=int, help="覆盖配置里的每块上限（characters）；请写到新的输出路径")
	return parser.parse_args()


def print_summary(manifest: dict) -> None:
	parameters, output = manifest["parameters"], manifest["output"]
	print(f"配置 {manifest['config']['path']}（max_chars={parameters['max_chars']} {parameters['unit']}）"
		f"，共 {output['total_chunks']} 块 → {output['path']}")
	for entry in manifest["inputs"]:
		print(f"  {entry['path']}：{entry['chunks']} 块" + ("（⚠️ 没有切出任何块）" if entry["chunks"] == 0 else ""))
	missing = [entry["path"] for entry in manifest["inputs"] if entry["effective_date"].startswith("null")]
	if missing:
		print(f"  ⚠️ effective_date 原文未声明，已填 null，未推断：{', '.join(missing)}")


def main() -> None:
	args = parse_args()
	out_path, manifest_path = Path(args.out), Path(args.out).with_suffix(".manifest.json")
	for path in (out_path, manifest_path):
		if path.exists():
			raise SystemExit(f"输出已存在，停止以免覆盖：{path}")
	config_path = Path(args.config)
	config = load_config(config_path, args.max_chars)
	try:
		chunks_by_file = chunk_corpus(Path(args.corpus), config)
	except ValueError as error:
		raise SystemExit(f"语料格式错误：{error}") from error
	chunks = [chunk for file_chunks in chunks_by_file.values() for chunk in file_chunks]
	chunks_jsonl = "".join(json.dumps(asdict(chunk), ensure_ascii=False) + "\n" for chunk in chunks)
	manifest = build_manifest(config_path, config, chunks_by_file, out_path, chunks_jsonl)

	out_path.parent.mkdir(parents=True, exist_ok=True)
	write_new(out_path, chunks_jsonl)
	write_new(manifest_path, json.dumps(manifest, ensure_ascii=False, indent="\t") + "\n")
	print_summary(manifest)


if __name__ == "__main__":
	main()
