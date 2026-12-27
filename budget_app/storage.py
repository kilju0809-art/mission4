"""JSONL 저장소와 파일 교체를 담당하는 모듈."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Iterator, TypeVar

from .models import AppError, Transaction, validate_amount, validate_category_name, validate_month

T = TypeVar("T")
DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "education", "health", "shopping", "etc")


def _write_jsonl_atomic(path: Path, records: Iterable[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    backup_temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            for record in records:
                temporary.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")))
                temporary.write("\n")
        if path.exists():
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=path.parent, prefix=f".{path.name}.", suffix=".bak.tmp", delete=False,
            ) as backup_temporary:
                backup_temporary_path = Path(backup_temporary.name)
            shutil.copyfile(path, backup_temporary_path)
            os.replace(backup_temporary_path, path.with_name(f"{path.name}.bak"))
            backup_temporary_path = None
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        for temporary in (temporary_path, backup_temporary_path):
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass


def _read_jsonl(path: Path, convert: Callable[[dict[str, object]], T]) -> Iterator[T]:
    try:
        with path.open("r", encoding="utf-8") as source:
            for line_number, line in enumerate(source, start=1):
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                    if not isinstance(raw, dict):
                        raise ValueError("JSONL 행은 객체여야 합니다.")
                    yield convert(raw)
                except (json.JSONDecodeError, ValueError, TypeError, AppError) as exc:
                    raise AppError(
                        f"저장 파일 {path.name}의 {line_number}번째 줄을 읽을 수 없습니다. "
                        "파일을 백업한 뒤 해당 줄의 JSON과 필드를 확인하세요."
                    ) from exc
    except UnicodeDecodeError as exc:
        raise AppError(f"저장 파일 {path.name}의 문자인코딩이 올바르지 않습니다. UTF-8 파일인지 확인하세요.") from exc


def _transaction_key(transaction: Transaction) -> tuple[str, int, str]:
    suffix = transaction.id.rsplit("-", 1)[-1]
    number = int(suffix) if suffix.isdigit() else 0
    return transaction.date, number, transaction.id


def _transaction_from_json(data: dict[str, object]) -> Transaction:
    try:
        return Transaction.from_dict(data)  # type: ignore[arg-type]
    except ValueError as exc:
        raise ValueError("거래 데이터 오류") from exc


class TransactionRepository:
    """날짜 최신순 JSONL 거래 저장소. 조회는 한 줄씩 읽습니다."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def iter_transactions(self) -> Iterator[Transaction]:
        yield from _read_jsonl(self.path, _transaction_from_json)

    def next_id_number(self) -> int:
        largest = 0
        for transaction in self.iter_transactions():
            suffix = transaction.id.rsplit("-", 1)[-1]
            if suffix.isdigit():
                largest = max(largest, int(suffix))
        return largest + 1

    def _merged_records(self, additions: list[Transaction]) -> Iterator[dict[str, object]]:
        old = iter(self.iter_transactions())
        new = iter(sorted(additions, key=_transaction_key, reverse=True))
        old_item = next(old, None)
        new_item = next(new, None)
        while old_item is not None or new_item is not None:
            if new_item is None or (old_item is not None and _transaction_key(old_item) >= _transaction_key(new_item)):
                yield old_item.to_dict()  # type: ignore[union-attr]
                old_item = next(old, None)
            else:
                yield new_item.to_dict()
                new_item = next(new, None)

    def add_many(self, additions: list[Transaction]) -> None:
        if additions:
            _write_jsonl_atomic(self.path, self._merged_records(additions))

    def update(self, transaction_id: str, transform: Callable[[Transaction], Transaction]) -> Transaction | None:
        # First locate and validate the target without changing the original file.
        found = next((item for item in self.iter_transactions() if item.id == transaction_id), None)
        if found is None:
            return None
        updated = transform(found)
        remaining = (transaction for transaction in self.iter_transactions() if transaction.id != transaction_id)
        _write_jsonl_atomic(self.path, self._merge_iterables(remaining, iter((updated,))))
        return updated

    @staticmethod
    def _merge_iterables(old: Iterator[Transaction], new: Iterator[Transaction]) -> Iterator[dict[str, object]]:
        old_item = next(old, None)
        new_item = next(new, None)
        while old_item is not None or new_item is not None:
            if new_item is None or (old_item is not None and _transaction_key(old_item) >= _transaction_key(new_item)):
                yield old_item.to_dict()  # type: ignore[union-attr]
                old_item = next(old, None)
            else:
                yield new_item.to_dict()
                new_item = next(new, None)

    def delete(self, transaction_id: str) -> bool:
        found = False

        def records() -> Iterator[dict[str, object]]:
            nonlocal found
            for transaction in self.iter_transactions():
                if transaction.id == transaction_id:
                    found = True
                else:
                    yield transaction.to_dict()

        _write_jsonl_atomic(self.path, records())
        return found


@dataclass(frozen=True, slots=True)
class Budget:
    month: str
    amount: int


class CategoryStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def iter_categories(self) -> Iterator[str]:
        def convert(data: dict[str, object]) -> str:
            name = data.get("name")
            if not isinstance(name, str):
                raise ValueError("카테고리명이 없습니다.")
            return validate_category_name(name)

        yield from _read_jsonl(self.path, convert)

    def list(self) -> list[str]:
        return sorted(self.iter_categories(), key=str.casefold)

    def add(self, name: str) -> bool:
        name = validate_category_name(name)
        existing = self.list()
        if name in existing:
            return False
        _write_jsonl_atomic(self.path, ({"name": item} for item in [*existing, name]))
        return True

    def remove(self, name: str) -> bool:
        existing = self.list()
        if name not in existing:
            return False
        _write_jsonl_atomic(self.path, ({"name": item} for item in existing if item != name))
        return True


class BudgetStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    @staticmethod
    def _convert(data: dict[str, object]) -> Budget:
        month = validate_month(data.get("month"))  # type: ignore[arg-type]
        amount = validate_amount(data.get("amount"))  # type: ignore[arg-type]
        return Budget(month=month, amount=amount)

    def iter_budgets(self) -> Iterator[Budget]:
        yield from _read_jsonl(self.path, self._convert)

    def get(self, month: str) -> Budget | None:
        for budget in self.iter_budgets():
            if budget.month == month:
                return budget
        return None

    def set(self, month: str, amount: int) -> Budget:
        budget = Budget(validate_month(month), validate_amount(amount))
        # The budget file is small, while the full rewrite keeps each month unique.
        current = list(self.iter_budgets())
        by_month = {item.month: item for item in current}
        by_month[month] = budget
        _write_jsonl_atomic(
            self.path,
            ({"month": item.month, "amount": item.amount} for item in sorted(by_month.values(), key=lambda item: item.month, reverse=True)),
        )
        return budget


class DataFiles:
    """프로그램 파일을 만들고 세 저장소를 초기화합니다."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        try:
            directory.mkdir(parents=True, exist_ok=True)
            self.transactions_path = directory / "transactions.jsonl"
            self.categories_path = directory / "categories.jsonl"
            self.budgets_path = directory / "budgets.jsonl"
            for path in (self.transactions_path, self.categories_path, self.budgets_path):
                path.touch(exist_ok=True)
            if self.categories_path.stat().st_size == 0:
                _write_jsonl_atomic(self.categories_path, ({"name": name} for name in DEFAULT_CATEGORIES))
        except OSError as exc:
            raise AppError(f"저장 폴더 {directory}를 준비할 수 없습니다. 폴더 권한과 경로를 확인하세요.") from exc
        self.transactions = TransactionRepository(self.transactions_path)
        self.categories = CategoryStore(self.categories_path)
        self.budgets = BudgetStore(self.budgets_path)

    @contextmanager
    def exclusive_lock(self) -> Iterator[None]:
        """직렬화해 CLI 프로세스가 동시에 저장 파일을 바꾸지 않도록 합니다."""
        lock_path = self.directory / ".budget_app.lock"
        try:
            lock_file = lock_path.open("a+b")
        except OSError as exc:
            raise AppError(f"저장 폴더 {self.directory}의 잠금을 열 수 없습니다. 경로와 권한을 확인하세요.") from exc
        with lock_file:
            if os.name == "nt":
                import msvcrt

                try:
                    lock_file.seek(0, os.SEEK_END)
                    if lock_file.tell() == 0:
                        lock_file.write(b"\0")
                        lock_file.flush()
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
                except OSError as exc:
                    raise AppError("저장 폴더 잠금을 얻지 못했습니다. 다른 실행을 마친 뒤 다시 시도하세요.") from exc
                try:
                    yield
                finally:
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                try:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                except OSError as exc:
                    raise AppError("저장 폴더 잠금을 얻지 못했습니다. 다른 실행을 마친 뒤 다시 시도하세요.") from exc
                try:
                    yield
                finally:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
