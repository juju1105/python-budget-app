import re
from dataclasses import dataclass
from datetime import date
from uuid import uuid4


def day(value: str) -> str:
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise ValueError("유효한 날짜를 입력하세요 (예: 2024-01-15)")


def month(value: str) -> str:
    try:
        day(value + "-01")
    except ValueError:
        raise ValueError("월은 YYYY-MM 형식으로 입력하세요 (예: 2024-01)")
    return value


def positive(value: str | int) -> int:
    if not re.fullmatch("[0-9]+", str(value)) or int(value) <= 0:
        raise ValueError("금액과 개수는 0보다 큰 정수로 입력하세요")
    return int(value)


def new_id() -> str:
    return "TX-" + uuid4().hex


@dataclass(frozen=True)
class Transaction:
    id: str
    date: str
    type: str
    category: str
    amount: int
    memo: str = ""
    tags: str = ""
    occurrence: str = ""

    def validate(self, categories: set[str]) -> None:
        if not all(isinstance(v, str) for k, v in vars(self).items() if k != "amount"):
            raise ValueError("거래 문자열 필드를 확인하세요")
        if not self.id or type(self.amount) is not int:
            raise ValueError("거래 ID 또는 정수 금액을 확인하세요")
        day(self.date)
        positive(self.amount)
        if self.type not in ("income", "expense"):
            raise ValueError("타입은 income 또는 expense입니다")
        if self.category not in categories:
            raise ValueError(f"미등록 카테고리 {self.category!r} (category add로 등록하세요)")

    def order(self) -> int:
        return -int(self.date.replace("-", ""))
