"""把一次 service 调用包成第 04 步约定的响应：成功 success_response，ContractError → error_response。

只处理 ContractError；其他异常（程序错误）照常抛出，不伪装成对外错误。审计已经由 service 写好，这里不再写。
"""

from collections.abc import Callable

from carekind_w8.domain.errors import ContractError
from carekind_w8.domain.models import JsonValue, error_response, success_response


def respond(request_id: str, call: Callable[[], object]) -> dict[str, JsonValue]:
	try:
		result = call()
	except ContractError as error:
		return error_response(request_id, error)
	return success_response(request_id, result)
