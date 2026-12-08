"""rag/build_index.py 的离线测试：用假的向量模型，不加载 torch、不下载模型。

在课程目录运行：python3 -B -m unittest -v rag.test_build_index
"""

import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path

from rag.build_index import IndexBuildError, build_index, verify_inputs
from rag.embed import COURSE_DIR, DEFAULT_EMBEDDING_CONFIG

CHUNKS = COURSE_DIR / "artifacts" / "chunks.v2.jsonl"
DIMENSION = 4


class FakeEmbedder:
	"""按文本长度生成确定的单位向量；is_normalized=False 时故意返回长度不为 1 的向量。"""

	def __init__(self, config, is_normalized=True, fail=False):
		self.config, self.load_seconds, self.revision, self.dimension = config, 0.0, config.model_revision, DIMENSION
		self.is_normalized, self.fail = is_normalized, fail

	def token_counts(self, texts):
		return [len(text) for text in texts]

	def encode_documents(self, texts):
		if self.fail:
			raise RuntimeError("模拟的编码失败")
		vectors = [[float(len(text)), 1.0, 2.0, 3.0] for text in texts]
		if not self.is_normalized:
			return vectors
		return [[value / math.sqrt(sum(v * v for v in vector)) for value in vector] for vector in vectors]


def temp_out():
	return Path(tempfile.mkdtemp()) / "index"


class BuildIndex(unittest.TestCase):
	def test_successful_build_writes_three_matching_files(self):
		out = temp_out()
		manifest = build_index(CHUNKS, out, DEFAULT_EMBEDDING_CONFIG, FakeEmbedder)
		saved_files = sorted(path.name for path in out.iterdir())
		self.assertEqual(saved_files, ["chunks.jsonl", "manifest.json", "vectors.jsonl"])
		vectors = [json.loads(line) for line in (out / "vectors.jsonl").read_text(encoding="utf-8").splitlines()]
		chunks = [json.loads(line) for line in CHUNKS.read_text(encoding="utf-8").splitlines()]
		self.assertEqual([row["chunk_id"] for row in vectors], [chunk["chunk_id"] for chunk in chunks])
		self.assertEqual(manifest["vector_count"], len(chunks))

	def test_existing_output_is_refused(self):
		out = temp_out()
		out.mkdir()
		with self.assertRaisesRegex(IndexBuildError, "已存在"):
			build_index(CHUNKS, out, DEFAULT_EMBEDDING_CONFIG, FakeEmbedder)

	def test_failed_build_leaves_no_output_and_can_rerun(self):
		out = temp_out()
		with self.assertRaisesRegex(RuntimeError, "模拟的编码失败"):
			build_index(CHUNKS, out, DEFAULT_EMBEDDING_CONFIG, lambda config: FakeEmbedder(config, fail=True))
		self.assertEqual(list(out.parent.iterdir()), [])
		build_index(CHUNKS, out, DEFAULT_EMBEDDING_CONFIG, FakeEmbedder)
		self.assertTrue((out / "manifest.json").is_file())

	def test_unnormalized_vectors_fail_verification_and_are_cleaned_up(self):
		out = temp_out()
		with self.assertRaisesRegex(IndexBuildError, "归一化"):
			build_index(CHUNKS, out, DEFAULT_EMBEDDING_CONFIG, lambda config: FakeEmbedder(config, is_normalized=False))
		self.assertEqual(list(out.parent.iterdir()), [])

	def test_tampered_chunks_fail_input_check(self):
		folder = Path(tempfile.mkdtemp())
		tampered = folder / "chunks.v2.jsonl"
		tampered.write_text(CHUNKS.read_text(encoding="utf-8").replace("24小时", "48小时"), encoding="utf-8")
		shutil.copy(CHUNKS.with_suffix(".manifest.json"), folder / "chunks.v2.manifest.json")
		with self.assertRaisesRegex(IndexBuildError, "哈希与构建清单不一致"):
			verify_inputs(tampered)


if __name__ == "__main__":
	unittest.main()
