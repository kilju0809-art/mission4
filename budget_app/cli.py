"""명령줄 인터페이스와 사용자 입력 처리."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Callable

from .models import AppError, parse_tags, validate_amount, validate_category_name, validate_date, validate_type
from .service import BudgetService, SearchCriteria, Summary
from .storage import DataFiles


def _add_help(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-help", action="help", help="사용 방법을 표시하고 종료합니다.")


def _add_data_dir(parser: argparse.ArgumentParser, *, default: object = argparse.SUPPRESS) -> None:
    parser.add_argument(
        "-data-dir", type=Path, default=default,
        help="저장 폴더를 지정합니다. 기본값은 ./data입니다.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m budget_app",
        description="JSONL 파일에 수입, 지출, 카테고리와 예산을 저장하는 용돈 기입장입니다.",
    )
    _add_help(parser)
    _add_data_dir(parser, default=Path("data"))
    commands = parser.add_subparsers(dest="command", required=True, title="명령")

    add_parser = commands.add_parser("add", help="대화형으로 거래를 추가합니다.")
    _add_help(add_parser)
    _add_data_dir(add_parser)

    list_parser = commands.add_parser("list", help="거래를 최신순으로 표시합니다.")
    _add_help(list_parser)
    _add_data_dir(list_parser)
    list_parser.add_argument("-limit", type=int, default=20, help="표시할 최대 건수 (기본값: 20)")

    search_parser = commands.add_parser("search", help="조건에 맞는 거래를 최신순으로 검색합니다.")
    _add_help(search_parser)
    _add_data_dir(search_parser)
    search_parser.add_argument("-from", "--from", dest="from_date", help="시작일 YYYY-MM-DD")
    search_parser.add_argument("-to", "--to", dest="to_date", help="종료일 YYYY-MM-DD")
    search_parser.add_argument("-category", help="카테고리")
    search_parser.add_argument("-type", choices=("income", "expense"), dest="transaction_type", help="income 또는 expense")
    search_parser.add_argument("-q", help="메모에 포함된 검색어")
    search_parser.add_argument("-tag", help="일치하는 태그")

    summary_parser = commands.add_parser("summary", help="월별 수입, 지출, 잔액과 지출 순위를 표시합니다.")
    _add_help(summary_parser)
    _add_data_dir(summary_parser)
    summary_parser.add_argument("-month", required=True, help="요약할 월 YYYY-MM")
    summary_parser.add_argument("-top", type=int, default=5, help="표시할 지출 카테고리 수 (기본값: 5)")

    budget_parser = commands.add_parser("budget", help="월 예산을 설정합니다.")
    _add_help(budget_parser)
    _add_data_dir(budget_parser)
    budget_commands = budget_parser.add_subparsers(dest="budget_command", required=True)
    budget_set = budget_commands.add_parser("set", help="월 예산을 저장합니다.")
    _add_help(budget_set)
    _add_data_dir(budget_set)
    budget_set.add_argument("-month", required=True, help="예산 월 YYYY-MM")
    budget_set.add_argument("-amount", required=True, help="1 이상의 정수 금액")

    category_parser = commands.add_parser("category", help="카테고리를 추가, 조회 또는 삭제합니다.")
    _add_help(category_parser)
    _add_data_dir(category_parser)
    category_commands = category_parser.add_subparsers(dest="category_command", required=True)
    category_add = category_commands.add_parser("add", help="대화형으로 카테고리를 추가합니다.")
    _add_help(category_add)
    _add_data_dir(category_add)
    category_list = category_commands.add_parser("list", help="카테고리를 표시합니다.")
    _add_help(category_list)
    _add_data_dir(category_list)
    category_remove = category_commands.add_parser("remove", help="사용하지 않는 카테고리를 삭제합니다.")
    _add_help(category_remove)
    _add_data_dir(category_remove)
    category_remove.add_argument("-name", help="삭제할 카테고리명. 생략하면 대화형으로 입력합니다.")

    update_parser = commands.add_parser("update", help="거래를 옵션 방식으로 수정합니다.")
    _add_help(update_parser)
    _add_data_dir(update_parser)
    update_parser.add_argument("--id", required=True, help="수정할 거래 ID")
    update_parser.add_argument("-date", help="날짜 YYYY-MM-DD")
    update_parser.add_argument("-type", choices=("income", "expense"), dest="transaction_type", help="income 또는 expense")
    update_parser.add_argument("-category", help="등록된 카테고리")
    update_parser.add_argument("-amount", help="1 이상의 정수 금액")
    update_parser.add_argument("-memo", help="메모. 빈 문자열을 지정하면 지웁니다.")
    update_parser.add_argument("-tags", help="쉼표로 구분한 태그. 빈 문자열을 지정하면 지웁니다.")

    delete_parser = commands.add_parser("delete", help="ID로 거래를 삭제합니다.")
    _add_help(delete_parser)
    _add_data_dir(delete_parser)
    delete_parser.add_argument("--id", required=True, help="삭제할 거래 ID")

    import_parser = commands.add_parser("import", help="CSV 거래를 가져옵니다.")
    _add_help(import_parser)
    _add_data_dir(import_parser)
    import_parser.add_argument("--from", dest="source", required=True, type=Path, help="가져올 CSV 경로")

    export_parser = commands.add_parser("export", help="조건에 맞는 거래를 CSV로 내보냅니다.")
    _add_help(export_parser)
    _add_data_dir(export_parser)
    export_parser.add_argument("--out", required=True, type=Path, help="생성할 CSV 경로")
    export_parser.add_argument("-month", help="내보낼 월 YYYY-MM")
    export_parser.add_argument("-from", "--from", dest="from_date", help="시작일 YYYY-MM-DD")
    export_parser.add_argument("-to", "--to", dest="to_date", help="종료일 YYYY-MM-DD")

    return parser


def _prompt_validated(label: str, validator: Callable[[str], object], hint: str) -> object:
    while True:
        value = input(label).strip()
        try:
            return validator(value)
        except AppError as exc:
            print(f"[오류] {exc}")
            print(f"[힌트] {hint}")


def _prompt_add(service: BudgetService) -> None:
    transaction_date = _prompt_validated("날짜(YYYY-MM-DD): ", validate_date, "예: 2025-01-15")
    transaction_type = _prompt_validated("타입(income/expense): ", validate_type, "income 또는 expense")
    categories = service.list_categories()
    while True:
        category = str(_prompt_validated("카테고리: ", validate_category_name, "category list에서 등록된 카테고리를 확인하세요."))
        if category in categories:
            break
        print(f"[오류] 등록되지 않은 카테고리입니다: {category}")
        print("[힌트] category list로 확인하거나 category add로 먼저 등록하세요.")
    amount = _prompt_validated("금액(양수 정수): ", validate_amount, "예: 15000")
    memo = input("메모(선택): ").strip()
    tags = parse_tags(input("태그(쉼표로 구분, 없으면 엔터): "))
    transaction = service.add_transaction(
        str(transaction_date), str(transaction_type), category, int(amount), memo, tags,
    )
    print(f"[저장 완료] id={transaction.id}")


def _print_transactions(transactions: object) -> int:
    count = 0
    for transaction in transactions:  # type: ignore[union-attr]
        print(
            f"{transaction.id} | {transaction.date} | {transaction.type:<7} | "
            f"{transaction.category} | {transaction.amount} | {transaction.memo}"
        )
        count += 1
    if count == 0:
        print("데이터 없음")
    return count


def _print_summary(summary: Summary) -> None:
    if summary.transaction_count == 0:
        print(f"{summary.month}: 데이터 없음")
        if summary.budget:
            print(f"예산: {summary.budget.amount}원 (사용률 0.0%)")
        return
    print(f"총 수입: {summary.income}원")
    print(f"총 지출: {summary.expense}원")
    print(f"잔액: {summary.balance}원")
    if summary.budget:
        usage = summary.expense / summary.budget.amount * 100
        print(f"예산: {summary.budget.amount}원 (사용률 {usage:.1f}%)")
        if summary.expense > summary.budget.amount:
            print("[예산 초과 경고] 이번 달 지출이 설정한 예산을 초과했습니다.")
    print()
    print("지출 카테고리 TOP")
    if not summary.top_expenses:
        print("지출 데이터 없음")
    else:
        for rank, (category, amount) in enumerate(summary.top_expenses, start=1):
            print(f"{rank}) {category} {amount}원")


def _run(args: argparse.Namespace, service: BudgetService) -> None:
    if args.command == "add":
        _prompt_add(service)
    elif args.command == "list":
        if args.limit < 1:
            raise AppError("-limit은 1 이상의 정수여야 합니다. 예: -limit 20")
        _print_transactions(service.iter_transactions(args.limit))
    elif args.command == "search":
        criteria = SearchCriteria(args.from_date, args.to_date, args.category, args.transaction_type, args.q, args.tag)
        _print_transactions(service.search(criteria))
    elif args.command == "summary":
        _print_summary(service.make_summary(args.month, args.top))
    elif args.command == "budget":
        budget = service.set_budget(args.month, args.amount)
        print(f"[저장 완료] {budget.month} 예산 {budget.amount}원")
    elif args.command == "category":
        if args.category_command == "add":
            name = str(_prompt_validated("카테고리명: ", validate_category_name, "비어 있지 않은 카테고리명을 입력하세요."))
            if service.add_category(name):
                print(f"[저장 완료] category={name}")
            else:
                raise AppError(f"이미 등록된 카테고리입니다: {name}")
        elif args.category_command == "list":
            names = service.list_categories()
            if names:
                for name in names:
                    print(f"- {name}")
            else:
                print("등록된 카테고리가 없습니다. category add로 추가하세요.")
        else:
            name = args.name
            if name is None:
                name = str(_prompt_validated("삭제할 카테고리명: ", validate_category_name, "category list에서 이름을 확인하세요."))
            if not service.remove_category(name):
                raise AppError(f"등록되지 않은 카테고리입니다: {name}")
            print(f"[삭제 완료] category={name}")
    elif args.command == "update":
        changes: dict[str, object] = {}
        for argument, field in (("date", "date"), ("transaction_type", "type"), ("category", "category"), ("amount", "amount"), ("memo", "memo")):
            value = getattr(args, argument)
            if value is not None:
                changes[field] = value
        if args.tags is not None:
            changes["tags"] = parse_tags(args.tags)
        transaction = service.update_transaction(args.id, changes)
        if transaction is None:
            raise AppError(f"거래 ID를 찾을 수 없습니다: {args.id}. list로 ID를 확인하세요.")
        print(f"[수정 완료] id={transaction.id}")
    elif args.command == "delete":
        if not service.delete_transaction(args.id):
            raise AppError(f"거래 ID를 찾을 수 없습니다: {args.id}. list로 ID를 확인하세요.")
        print(f"[삭제 완료] id={args.id}")
    elif args.command == "import":
        result = service.import_csv(args.source)
        print(f"[완료] imported={result.imported}, skipped={result.skipped}")
        for error in result.errors[:5]:
            print(f"[건너뜀] {error}")
        if len(result.errors) > 5:
            print(f"[안내] 나머지 오류 {len(result.errors) - 5}건은 생략했습니다.")
    elif args.command == "export":
        count = service.export_csv(args.out, args.month, args.from_date, args.to_date)
        print(f"[완료] {args.out} ({count} records)")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        files = DataFiles(args.data_dir)
        with files.exclusive_lock():
            _run(args, BudgetService(files))
        return 0
    except AppError as exc:
        print(f"[오류] {exc}", file=sys.stderr)
        return 2
    except (OSError, csv.Error) as exc:
        print(f"[오류] 파일을 처리할 수 없습니다: {exc}. 파일 경로와 권한을 확인하세요.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\n[안내] 사용자가 작업을 취소했습니다.", file=sys.stderr)
        return 130
    except EOFError:
        print("\n[안내] 입력이 끝나 작업을 취소했습니다.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(
            f"[오류] 예상하지 못한 내부 오류가 발생했습니다 ({type(exc).__name__}). "
            "입력값과 저장 파일을 확인하고 다시 시도하세요.",
            file=sys.stderr,
        )
        return 1

