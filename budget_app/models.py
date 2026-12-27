"""애플리케이션에서 사용하는 데이터 구조와 입력 검증."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Literal

TransactionType = Literal["income", "expense"]


class AppError(Exception):
    """사용자에게 원인과 해결 방법을 안내할 수 있는 오류."""


@dataclass(frozen=True, slots=True)
class Transaction:
    id: str
    type: TransactionType
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["tags"] = list(self.tags)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Transaction:
        try:
            transaction_id = str(data["id"])
            transaction_type = data["type"]
            transaction_date = data["date"]
            amount = data["amount"]
            category = data["category"]
            memo = data.get("memo", "")
            tags = data.get("tags", [])
            transaction_date = validate_date(transaction_date)
            transaction_type = validate_type(transaction_type)
            amount = validate_amount(amount)
            category = validate_category_name(category)
            if not transaction_id or not isinstance(memo, str):
                raise ValueError
            if not isinstance(tags, (list, tuple)) or not all(isinstance(tag, str) for tag in tags):
                raise ValueError
            return cls(
                id=transaction_id,
                type=transaction_type,
                date=transaction_date,
                amount=amount,
                category=category,
                memo=memo,
                tags=tuple(tags),
            )
        except (KeyError, TypeError, ValueError, AppError) as exc:
            raise ValueError("거래 데이터의 필드 또는 값이 올바르지 않습니다.") from exc


def validate_date(value: str) -> str:
    if not isinstance(value, str):
        raise AppError("날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식으로 입력하세요. 예: 2025-01-15")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise AppError("날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식으로 입력하세요. 예: 2025-01-15") from exc
    if parsed.isoformat() != value:
        raise AppError("날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식으로 입력하세요. 예: 2025-01-15")
    return value


def validate_month(value: str) -> str:
    if not isinstance(value, str) or len(value) != 7 or value[4] != "-":
        raise AppError("월 형식이 올바르지 않습니다. YYYY-MM 형식으로 입력하세요. 예: 2025-01")
    try:
        year, month = (int(part) for part in value.split("-"))
        date(year, month, 1)
    except (ValueError, TypeError) as exc:
        raise AppError("월 형식이 올바르지 않습니다. YYYY-MM 형식으로 입력하세요. 예: 2025-01") from exc
    return value


def validate_type(value: str) -> TransactionType:
    if value not in ("income", "expense"):
        raise AppError("타입은 income 또는 expense여야 합니다. 예: expense")
    return value


def validate_amount(value: int | str) -> int:
    if isinstance(value, bool):
        raise AppError("금액은 1 이상의 정수여야 합니다. 예: 15000")
    try:
        amount = int(value)
    except (TypeError, ValueError) as exc:
        raise AppError("금액은 1 이상의 정수여야 합니다. 예: 15000") from exc
    if str(value).strip() not in (str(amount), f"+{amount}") or amount <= 0:
        raise AppError("금액은 1 이상의 정수여야 합니다. 예: 15000")
    return amount


def validate_category_name(value: str) -> str:
    if not isinstance(value, str):
        raise AppError("카테고리명은 비어 있을 수 없습니다.")
    name = value.strip()
    if not name:
        raise AppError("카테고리명은 비어 있을 수 없습니다. 예: food")
    if len(name) > 40 or any(character in name for character in "\r\n|"):
        raise AppError("카테고리명은 40자 이내로 입력하세요. 줄바꿈과 | 문자는 사용할 수 없습니다.")
    return name


def parse_tags(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(dict.fromkeys(tag.strip() for tag in value.split(",") if tag.strip()))
