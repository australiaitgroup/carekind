"""W8 第 04 步：稳定的错误代码和对外错误信息。

错误分两层：
- 对外信息（to_public_dict）：只含错误代码、固定说明、是否可重试、调用者该怎么做，以及调用者自己传入的字段名。
- 内部诊断（internal_detail）：只给日志和排查用，永远不进对外信息。

两层都不能放转录正文、住户资料、SQL、stacktrace 或未授权对象的信息；内部诊断也只写 ID 和原因类别。
MCP 的 isError 和协议错误映射留到接 MCP 的步骤再做，这里不依赖 MCP。
"""

from dataclasses import dataclass
from enum import Enum


class ErrorCode(str, Enum):
	INVALID_ARGUMENT = "INVALID_ARGUMENT"
	ACCESS_DENIED = "ACCESS_DENIED"
	RESOURCE_UNAVAILABLE = "RESOURCE_UNAVAILABLE"
	CONFIRMATION_REQUIRED = "CONFIRMATION_REQUIRED"
	VERSION_CONFLICT = "VERSION_CONFLICT"
	IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
	DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"


@dataclass(frozen=True)
class ErrorRule:
	meaning: str
	public_message: str
	# 程序能否原样自动重试；需要人先处理的情况一律是 False
	retryable: bool
	caller_action: str


ERROR_RULES: dict[ErrorCode, ErrorRule] = {
	ErrorCode.INVALID_ARGUMENT: ErrorRule(
		meaning="输入格式或范围错误，或请求里带了不接受的字段",
		public_message="请求参数格式或范围不正确。",
		retryable=False,
		caller_action="按 field 和 reason 修改请求后再发",
	),
	ErrorCode.ACCESS_DENIED: ErrorRule(
		meaning="当前身份的角色不允许执行这一类操作",
		public_message="当前身份不能执行此类操作。",
		retryable=False,
		caller_action="不要换参数重试；需要时由有相应角色的人操作",
	),
	ErrorCode.RESOURCE_UNAVAILABLE: ErrorRule(
		# 不存在和无权查看用同一个代码、同一句话，避免让调用者试探出未授权对象是否存在
		meaning="对象不存在，或对当前身份不可见",
		public_message="请求的对象不存在，或当前身份无权查看。",
		retryable=False,
		caller_action="核对 ID 和班次分配；不要逐个试探其他 ID",
	),
	ErrorCode.CONFIRMATION_REQUIRED: ErrorRule(
		meaning="转录的当前版本还没有经过人工确认",
		public_message="转录的当前版本尚未经人工确认，不能创建 Draft。",
		retryable=False,
		caller_action="请员工先检查并确认当前版本的转录，再重新发起",
	),
	ErrorCode.VERSION_CONFLICT: ErrorRule(
		meaning="请求里的 expected_transcript_version 不是转录的当前版本",
		public_message="预期的转录版本不是当前版本。",
		retryable=False,
		caller_action="由人查看 details 里的当前版本并重新确认后，再决定是否用当前版本号重新发起",
	),
	ErrorCode.IDEMPOTENCY_CONFLICT: ErrorRule(
		meaning="同一个 idempotency_key 已用于内容不同的创建请求",
		public_message="这个 idempotency_key 已用于内容不同的创建请求。",
		retryable=False,
		caller_action="新的创建请求要用新的 idempotency_key；重试旧请求时内容必须完全相同",
	),
	ErrorCode.DEPENDENCY_UNAVAILABLE: ErrorRule(
		meaning="底层存储或政策检索暂时不可用",
		public_message="依赖的存储或检索服务暂时不可用。",
		retryable=True,
		caller_action="稍后重试；创建 Draft 时用同一个 idempotency_key 重试，避免重复创建",
	),
}

PublicDetail = str | int


class ContractError(Exception):
	"""用例失败时抛出的唯一错误类型。

	str(error) 只给对外说明，内部诊断要显式读取 internal_detail，避免被误打印到对外响应。
	"""

	def __init__(self, code: ErrorCode, *, field: str | None = None, reason: str | None = None,
			public_details: dict[str, PublicDetail] | None = None, internal_detail: str = "") -> None:
		super().__init__(ERROR_RULES[code].public_message)
		self.code: ErrorCode = code
		# field、reason 来自固定的说明文字或调用者自己传的字段名，不回显调用者传入的值
		self.field: str | None = field
		self.reason: str | None = reason
		# 只放调用者本来就有权知道的值，例如已可见转录的当前版本号
		self.public_details: dict[str, PublicDetail] = dict(public_details or {})
		self.internal_detail: str = internal_detail

	def to_public_dict(self) -> dict[str, object]:
		rule = ERROR_RULES[self.code]
		public: dict[str, object] = {
			"code": self.code.value,
			"message": rule.public_message,
			"retryable": rule.retryable,
			"caller_action": rule.caller_action,
		}
		if self.field is not None:
			public["field"] = self.field
		if self.reason is not None:
			public["reason"] = self.reason
		if self.public_details:
			public["details"] = dict(self.public_details)
		return public


def invalid_argument(field: str, reason: str) -> ContractError:
	return ContractError(ErrorCode.INVALID_ARGUMENT, field=field, reason=reason)
