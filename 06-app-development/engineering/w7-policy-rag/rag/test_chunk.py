"""rag/chunk.py 的离线测试：没有空块、段落不丢、范围能取回原文、ID 稳定、元数据照原文。

在课程目录运行：python3 -B -m unittest -v rag.test_chunk
"""

import tempfile
import unittest
from pathlib import Path

from rag.chunk import COURSE_DIR, DEFAULT_CONFIG, HEADING_PATTERN, chunk_corpus, load_config, parse_front_matter

CONFIG = load_config(DEFAULT_CONFIG, None)
CORPUS_DIR = COURSE_DIR / "corpus"


def write_corpus(files):
	folder = Path(tempfile.mkdtemp())
	for name, content in files.items():
		(folder / name).write_text(content, encoding="utf-8")
	return folder


def only_file_chunks(chunks_by_file):
	# 临时目录在 macOS 上会被解析成 /private/var/...，所以不按路径取，直接取唯一文件的结果
	(chunks,) = chunks_by_file.values()
	return chunks


def front_matter(extra=""):
	return f'---\ndocument_id: demo\nversion: "1.0"\nstatus: current\nallowed_roles: [family]\n{extra}---\n'


def body_characters(text):
	"""正文里所有非标题行的非空白字符下标：这些字符都必须落在某个 chunk 里。"""
	_, body_start = parse_front_matter(text, "test")
	positions, line_start = set(), body_start
	for line in text[body_start:].split("\n"):
		if line.strip() and not HEADING_PATTERN.fullmatch(line.strip()):
			positions |= {line_start + i for i, char in enumerate(line) if not char.isspace()}
		line_start += len(line) + 1
	return positions


class RealCorpus(unittest.TestCase):
	def setUp(self):
		self.chunks_by_file = chunk_corpus(CORPUS_DIR, CONFIG)

	def test_three_policies_skip_directory_docs(self):
		self.assertEqual(sorted(self.chunks_by_file), [
			"corpus/staff-roster.md", "corpus/visiting-current.md", "corpus/visiting-retired.md",
		])

	def test_current_visiting_policy_has_one_chunk_per_section(self):
		chunks = self.chunks_by_file["corpus/visiting-current.md"]
		self.assertEqual([chunk.section_title for chunk in chunks], ["预约要求", "到场登记", "变更预约"])
		self.assertIn("本版本取代 1.0 版", chunks[0].text)
		self.assertIn("24小时", chunks[0].text)

	def test_no_empty_chunks_and_ranges_return_original_text(self):
		for path, chunks in self.chunks_by_file.items():
			text = (COURSE_DIR / path).read_bytes().decode("utf-8")
			for chunk in chunks:
				self.assertTrue(chunk.text.strip(), chunk.chunk_id)
				self.assertEqual(text[chunk.start_char:chunk.end_char], chunk.text, chunk.chunk_id)

	def test_no_body_paragraph_is_lost(self):
		for path, chunks in self.chunks_by_file.items():
			text = (COURSE_DIR / path).read_bytes().decode("utf-8")
			covered = {i for chunk in chunks for i in range(chunk.start_char, chunk.end_char)}
			self.assertLessEqual(body_characters(text), covered, path)

	def test_metadata_follows_each_file(self):
		first = {path: chunks[0] for path, chunks in self.chunks_by_file.items()}
		self.assertEqual(first["corpus/visiting-current.md"].status, "current")
		self.assertEqual(first["corpus/visiting-retired.md"].status, "retired")
		self.assertEqual(first["corpus/visiting-retired.md"].version, "1.0")
		self.assertEqual(first["corpus/staff-roster.md"].allowed_roles, ["staff"])
		self.assertTrue(all(chunk.effective_date is None for chunk in first.values()))

	def test_same_input_gives_same_ids_and_order(self):
		again = chunk_corpus(CORPUS_DIR, CONFIG)
		self.assertEqual(again, self.chunks_by_file)
		ids = [chunk.chunk_id for chunks in again.values() for chunk in chunks]
		self.assertEqual(len(ids), len(set(ids)))


class SplittingRules(unittest.TestCase):
	def test_long_paragraph_is_split_by_characters_without_loss(self):
		paragraph = "家属探访必须至少提前24小时向前台登记预约。" * 3
		folder = write_corpus({"long.md": front_matter() + "\n# 标题\n\n" + paragraph + "\n"})
		chunks = only_file_chunks(chunk_corpus(folder, load_config(DEFAULT_CONFIG, 10)))
		self.assertTrue(all(len(chunk.text) <= 10 for chunk in chunks))
		self.assertEqual("".join(chunk.text for chunk in chunks), paragraph)
		self.assertEqual([c.start_char for c in chunks[1:]], [c.end_char for c in chunks[:-1]])

	def test_headings_start_sections_and_multi_line_paragraph_stays_together(self):
		body = "\n# 政策\n\n## 预约\n\n第一行\n第二行\n\n## 取消\n\n联系前台。\n"
		chunks = only_file_chunks(chunk_corpus(write_corpus({"sections.md": front_matter() + body}), CONFIG))
		self.assertEqual([(c.section_id, c.section_title, c.text) for c in chunks], [
			("sec-02", "预约", "第一行\n第二行"),
			("sec-03", "取消", "联系前台。"),
		])

	def test_declared_effective_date_is_kept(self):
		folder = write_corpus({"dated.md": front_matter('effective_date: "2026-01-01"\n') + "\n正文。\n"})
		self.assertEqual(only_file_chunks(chunk_corpus(folder, CONFIG))[0].effective_date, "2026-01-01")

	def test_missing_required_metadata_is_an_error(self):
		broken = front_matter().replace("status: current\n", "")
		with self.assertRaisesRegex(ValueError, "缺少 status"):
			chunk_corpus(write_corpus({"broken.md": broken + "\n正文。\n"}), CONFIG)

	def test_policy_without_front_matter_is_an_error(self):
		with self.assertRaisesRegex(ValueError, "缺少 YAML front matter"):
			chunk_corpus(write_corpus({"plain.md": "# 没有文件头\n\n正文。\n"}), CONFIG)

	def test_directory_docs_are_skipped(self):
		folder = write_corpus({"README.md": "# 说明\n", "policy.md": front_matter() + "\n正文。\n"})
		self.assertEqual(len(only_file_chunks(chunk_corpus(folder, CONFIG))), 1)


if __name__ == "__main__":
	unittest.main()
