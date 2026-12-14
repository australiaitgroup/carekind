"""Clock 的真实实现：本机当前时间（带本机时区，去掉微秒，方便课堂阅读）。测试里用固定时钟。"""

from datetime import datetime


class SystemClock:
	def now(self) -> datetime:
		return datetime.now().astimezone().replace(microsecond=0)
