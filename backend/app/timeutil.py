"""시간 다루기 도우미. DB에는 UTC 시각을 ISO 문자열로 저장하고, 날짜 경계는 한국 시간으로 계산한다."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

SEOUL = ZoneInfo('Asia/Seoul')


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def stamp(value: datetime) -> str:
    """시각을 DB 저장용 UTC 문자열(마이크로초까지)로 바꾼다. 문자열 비교로 순서가 맞는다."""
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds')


def now_stamp() -> str:
    return stamp(utc_now())
