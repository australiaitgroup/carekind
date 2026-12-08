"""DeepSeek 最小冒烟测试：一份政策 + 一道问题。

不做检索、不读 golden cases、不带聊天历史、不提供工具。
只发送合成教学语料，不发送任何真实住户或客户数据。
"""

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI, OpenAIError

COURSE_DIR: Path = Path(__file__).resolve().parent.parent
POLICY_PATH: Path = COURSE_DIR / "corpus" / "visiting-current.md"
RUN_DIR: Path = COURSE_DIR / "runs" / "deepseek-smoke-001"
REQUIRED_SETTINGS: tuple[str, ...] = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL")

QUESTION: str = "家属探访需要提前多久预约？"
ANSWER_INSTRUCTIONS: str = (
	"你是养老机构的政策问答助手。只根据下面提供的政策回答问题，简短作答。"
	"政策中没有的信息，回答“无法根据现有资料确认”，不要猜测或编造。"
)


def load_settings() -> dict[str, str]:
	# override=False：已经设置的环境变量优先，.env 只补充缺失项
	load_dotenv(COURSE_DIR / ".env", override=False)
	settings = {name: os.getenv(name, "").strip() for name in REQUIRED_SETTINGS}
	missing = [name for name, value in settings.items() if not value]
	if missing:
		raise SystemExit(f"配置缺失：{', '.join(missing)}。请参考 .env.example 填写 {COURSE_DIR / '.env'}")
	return settings


def build_messages(policy_text: str) -> list[dict[str, str]]:
	# 每次都构造全新的 messages：只有作答要求、政策和问题
	return [
		{"role": "system", "content": ANSWER_INSTRUCTIONS},
		{"role": "user", "content": f"政策：\n{policy_text}\n问题：{QUESTION}"},
	]


def save_json(path: Path, content: dict) -> None:
	# 模式 "x"：文件已存在就报错，保证不覆盖
	with path.open("x", encoding="utf-8") as file:
		json.dump(content, file, ensure_ascii=False, indent=2)
		file.write("\n")


def main() -> None:
	if RUN_DIR.exists():
		raise SystemExit(f"运行目录已存在，停止以免覆盖：{RUN_DIR}")
	settings = load_settings()
	policy_text = POLICY_PATH.read_text(encoding="utf-8")
	# request.json 只记录 model 和 messages，不含密钥和请求头
	request = {"model": settings["LLM_MODEL"], "messages": build_messages(policy_text)}

	client = OpenAI(api_key=settings["LLM_API_KEY"], base_url=settings["LLM_BASE_URL"])
	try:
		response = client.chat.completions.create(**request)
	except OpenAIError as error:
		raise SystemExit(f"模型调用失败（{type(error).__name__}）：{error}") from error

	RUN_DIR.mkdir(parents=True)
	save_json(RUN_DIR / "request.json", request)
	save_json(RUN_DIR / "response.json", response.model_dump())

	# LLM 输出是外部输入：空回答明确报错，不用任何默认文字代替
	answer = response.choices[0].message.content if response.choices else None
	if not answer:
		raise SystemExit(f"模型没有返回回答，原始响应见 {RUN_DIR / 'response.json'}")
	print(answer)


if __name__ == "__main__":
	main()
