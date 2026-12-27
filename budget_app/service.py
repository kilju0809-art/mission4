"""입력 검증, 가계부 기능과 저장소를 연결하는 서비스 계층."""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from .decorators import friendly_errors, measure_time
from .models import (
    AppError,
    Transaction,
    TransactionType,
    parse_tags,
    validate_amount,
    validate_category_name,
    validate_date,
    validate_month,
    validate_type,
)
from .storage import Budget, DataFiles


@dataclass(frozen=True, slots=True)
class SearchCriteria:
    from_date: str | None = None
    to_date: str | None = None
    category: str | None = None
    transaction_type: TransactionType | None = None
    query: str | None = None
    tag: str | None = None


@dataclass(frozen=True, slots=True)
class Summary:
    month: str
    income: int
    expense: int
    top_expenses: tuple[tuple[str, int], ...]
    transaction_count: int
    budget: Budget | None

    @property
    def balance(self) -> int:
        return self.income - self.expense


@dataclass(frozen=True, slots=True)
class ImportResult:
    imported: int
    skipped: int
    errors: tuple[str, ...]


class BudgetService:
    def __init__(self, files: DataFiles) -> None:
        self.files = files

    @friendly_errors
    def add_transaction(
        self,
        transaction_date: str,
        transaction_type: str,
        category: str,
        amount: int | str,
        memo: str = "",
        tags: tuple[str, ...] = (),
    ) -> Transaction:
        transaction_date = validate_date(transaction_date)
        transaction_type = validate_type(transaction_type)
        category = validate_category_name(category)
        amount = validate_amount(amount)
        if category not in self.files.categories.list():
            raise AppError(f"등록되지 않은 카테고리입니다: {category}. category list로 확인하거나 category add로 등록하세요.")
        if not isinstance(memo, str):
            raise AppError("메모는 문자열로 입력하세요.")
        next_number = self.files.transactions.next_id_number()
        transaction = Transaction(
            id=f"TX-{next_number:06d}",
            type=transaction_type,
            date=transaction_date,
            amount=amount,
            category=category,
            memo=memo.strip(),
            tags=tuple(tags),
        )
        self.files.transactions.add_many([transaction])
        return transaction

    @friendly_errors
    def iter_transactions(self, limit: int | None = None) -> Iterator[Transaction]:
        count = 0
        for transaction in self.files.transactions.iter_transactions():
            if limit is not None and count >= limit:
                return
            yield transaction
            count += 1

    @friendly_errors
    def search(self, criteria: SearchCriteria) -> Iterator[Transaction]:
        from_date = validate_date(criteria.from_date) if criteria.from_date else None
        to_date = validate_date(criteria.to_date) if criteria.to_date else None
        if from_date and to_date and from_date > to_date:
            raise AppError("검색 시작일이 종료일보다 늦습니다. -from과 -to 날짜를 확인하세요.")
        category = validate_category_name(criteria.category) if criteria.category else None
        transaction_type = validate_type(criteria.transaction_type) if criteria.transaction_type else None
        for transaction in self.files.transactions.iter_transactions():
            if from_date and transaction.date < from_date:
                continue
            if to_date and transaction.date > to_date:
                continue
            if category and transaction.category != category:
                continue
            if transaction_type and transaction.type != transaction_type:
                continue
            if criteria.query and criteria.query.casefold() not in transaction.memo.casefold():
                continue
            if criteria.tag and not any(criteria.tag.casefold() == tag.casefold() for tag in transaction.tags):
                continue
            yield transaction

    @friendly_errors
    def update_transaction(self, transaction_id: str, changes: dict[str, object]) -> Transaction | None:
        allowed = {"date", "type", "category", "amount", "memo", "tags"}
        if not changes or not set(changes).issubset(allowed):
            raise AppError("수정할 항목을 하나 이상 지정하세요. update -help에서 사용법을 확인하세요.")

        def update(old: Transaction) -> Transaction:
            new_date = validate_date(str(changes.get("date", old.date)))
            new_type = validate_type(str(changes.get("type", old.type)))
            new_category = validate_category_name(str(changes.get("category", old.category)))
            new_amount = validate_amount(changes.get("amount", old.amount))  # type: ignore[arg-type]
            if new_category not in self.files.categories.list():
                raise AppError(f"등록되지 않은 카테고리입니다: {new_category}. category list로 확인하세요.")
            new_memo = changes.get("memo", old.memo)
            new_tags = changes.get("tags", old.tags)
            if not isinstance(new_memo, str) or not isinstance(new_tags, tuple):
                raise AppError("메모 또는 태그 입력을 확인하세요.")
            return Transaction(old.id, new_type, new_date, new_amount, new_category, new_memo.strip(), new_tags)

        return self.files.transactions.update(transaction_id, update)

    @friendly_errors
    def delete_transaction(self, transaction_id: str) -> bool:
        return self.files.transactions.delete(transaction_id)

    @friendly_errors
    def add_category(self, name: str) -> bool:
        return self.files.categories.add(name)

    @friendly_errors
    def list_categories(self) -> list[str]:
        return self.files.categories.list()

    @friendly_errors
    def remove_category(self, name: str) -> bool:
        name = validate_category_name(name)
        if name not in self.files.categories.list():
            return False
        if any(transaction.category == name for transaction in self.files.transactions.iter_transactions()):
            raise AppError(f"'{name}' 카테고리를 사용하는 거래가 있어 삭제할 수 없습니다. 해당 거래를 수정하거나 삭제하세요.")
        return self.files.categories.remove(name)

    @friendly_errors
    def set_budget(self, month: str, amount: int | str) -> Budget:
        return self.files.budgets.set(validate_month(month), validate_amount(amount))

    @friendly_errors
    @measure_time
    def make_summary(self, month: str, top: int = 5) -> Summary:
        month = validate_month(month)
        if top < 1:
            raise AppError("-top은 1 이상의 정수여야 합니다. 예: -top 5")
        income = 0
        expense = 0
        count = 0
        expense_by_category: defaultdict[str, int] = defaultdict(int)
        for transaction in self.files.transactions.iter_transactions():
            if transaction.date[:7] != month:
                continue
            count += 1
            if transaction.type == "income":
                income += transaction.amount
            else:
                expense += transaction.amount
                expense_by_category[transaction.category] += transaction.amount
        ranked = sorted(expense_by_category.items(), key=lambda item: (-item[1], item[0].casefold()))[:top]
        return Summary(month, income, expense, tuple(ranked), count, self.files.budgets.get(month))

    @friendly_errors
    @measure_time
    def import_csv(self, source_path: Path) -> ImportResult:
        imported_rows: list[tuple[str, str, str, int, str, tuple[str, ...]]] = []
        errors: list[str] = []
        categories = set(self.files.categories.list())
        try:
            with source_path.open("r", encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                required = {"date", "type", "category", "amount"}
                if reader.fieldnames is None or not required.issubset(reader.fieldnames):
                    missing = ", ".join(sorted(required - set(reader.fieldnames or [])))
                    raise AppError(f"CSV 헤더에 필수 열이 없습니다: {missing}. README의 CSV 스키마를 확인하세요.")
                for line_number, row in enumerate(reader, start=2):
                    try:
                        transaction_date = validate_date((row.get("date") or "").strip())
                        transaction_type = validate_type((row.get("type") or "").strip())
                        category = validate_category_name((row.get("category") or "").strip())
                        if category not in categories:
                            raise AppError(f"등록되지 않은 카테고리: {category}")
                        amount = validate_amount((row.get("amount") or "").strip())
                        memo = (row.get("memo") or "").strip()
                        tags = parse_tags(row.get("tags"))
                        imported_rows.append((transaction_date, transaction_type, category, amount, memo, tags))
                    except AppError as exc:
                        errors.append(f"{line_number}행: {exc}")
        except UnicodeDecodeError as exc:
            raise AppError("CSV를 UTF-8로 읽을 수 없습니다. UTF-8 형식으로 저장하세요.") from exc
        except OSError as exc:
            raise AppError(f"CSV 파일 {source_path}을 열 수 없습니다. 파일 경로와 권한을 확인하세요.") from exc

        next_number = self.files.transactions.next_id_number()
        transactions = [
            Transaction(f"TX-{next_number + index:06d}", kind, day, amount, category, memo, tags)
            for index, (day, kind, category, amount, memo, tags) in enumerate(imported_rows)
        ]
        self.files.transactions.add_many(transactions)
        return ImportResult(len(transactions), len(errors), tuple(errors))

    @friendly_errors
    def export_csv(
        self,
        output_path: Path,
        month: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> int:
        if month:
            month = validate_month(month)
        if from_date:
            from_date = validate_date(from_date)
        if to_date:
            to_date = validate_date(to_date)
        if bool(from_date) != bool(to_date):
            raise AppError("기간 내보내기는 -from과 -to를 함께 지정하세요.")
        if not month and not (from_date and to_date):
            raise AppError("내보낼 기간을 지정하세요. -month YYYY-MM 또는 -from 날짜 -to 날짜를 사용하세요.")
        if from_date and to_date and from_date > to_date:
            raise AppError("내보내기 시작일이 종료일보다 늦습니다. 날짜를 확인하세요.")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        count = 0
        try:
            with output_path.open("w", encoding="utf-8", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=("date", "type", "category", "amount", "memo", "tags"))
                writer.writeheader()
                for transaction in self.files.transactions.iter_transactions():
                    if month and transaction.date[:7] != month:
                        continue
                    if from_date and transaction.date < from_date:
                        continue
                    if to_date and transaction.date > to_date:
                        continue
                    writer.writerow({
                        "date": transaction.date,
                        "type": transaction.type,
                        "category": transaction.category,
                        "amount": transaction.amount,
                        "memo": transaction.memo,
                        "tags": ",".join(transaction.tags),
                    })
                    count += 1
        except OSError as exc:
            raise AppError(f"CSV 파일 {output_path}에 쓸 수 없습니다. 경로와 권한을 확인하세요.") from exc
        return count
