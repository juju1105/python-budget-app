import re
from dataclasses import dataclass
from datetime import date
from uuid import uuid4


class ValidationError(ValueError):
    """사용자가 수정할 수 있는 입력 오류와 다음 행동을 함께 전달한다."""

    def __init__(self, message: str, hint: str) -> None:
        super().__init__(message)
        self.hint = hint


def day(value: str) -> str:
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise ValidationError("유효하지 않은 날짜입니다", "달력에 있는 날짜를 YYYY-MM-DD로 입력하세요 (예: 2024-02-29)") from None


def month(value: str) -> str:
    try:
        day(value + "-01")
    except ValueError:
        raise ValidationError("월 형식이 잘못되었습니다", "YYYY-MM 형식으로 입력하세요 (예: 2024-01)") from None
    return value


def positive(value: str | int) -> int:
    if not re.fullmatch("[0-9]+", str(value)) or int(value) <= 0:
        raise ValidationError("금액과 개수는 0보다 큰 정수여야 합니다", "쉼표나 단위 없이 입력하세요 (예: 15000)")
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
            raise ValidationError("잘못된 거래 타입입니다", "수입은 income, 지출은 expense를 사용하세요")
        if self.category not in categories:
            raise ValidationError(f"미등록 카테고리 {self.category!r}", "category add로 먼저 등록하세요")

    def order(self) -> int:
        return -int(self.date.replace("-", ""))
