"""명령 실행에 공통으로 적용하는 데코레이터."""

from __future__ import annotations

import csv
import inspect
import sys
import time
from functools import wraps
from typing import Callable, Iterator, ParamSpec, TypeVar, cast

from .models import AppError

P = ParamSpec("P")
R = TypeVar("R")


def measure_time(function: Callable[P, R]) -> Callable[P, R]:
    """함수 실행 시간을 표준 오류에 기록합니다."""

    @wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        started = time.perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - started
            print(f"[실행시간] {function.__name__}: {elapsed:.4f}초", file=sys.stderr)

    return wrapper


def friendly_errors(function: Callable[P, R]) -> Callable[P, R]:
    """서비스 경계에서 예상 가능한 입력·저장 오류를 공통 AppError로 바꿉니다."""

    def translate(error: Exception) -> AppError:
        operation = function.__name__.replace("_", " ")
        if isinstance(error, OSError):
            message = f"{operation} 중 저장 파일을 처리하지 못했습니다. 경로와 권한을 확인하세요."
        elif isinstance(error, csv.Error):
            message = f"{operation} 중 CSV 형식 오류가 발생했습니다. UTF-8과 헤더, 열 구성을 확인하세요."
        else:
            message = f"{operation}의 입력 또는 저장 데이터 형식이 올바르지 않습니다. 명령 도움말과 입력값을 확인하세요."
        return AppError(message)

    if inspect.isgeneratorfunction(function):
        @wraps(function)
        def generator_wrapper(*args: P.args, **kwargs: P.kwargs) -> Iterator[object]:
            try:
                yield from cast(Iterator[object], function(*args, **kwargs))
            except AppError:
                raise
            except (OSError, csv.Error, ValueError, TypeError) as error:
                raise translate(error) from error

        return cast(Callable[P, R], generator_wrapper)

    @wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return function(*args, **kwargs)
        except AppError:
            raise
        except (OSError, csv.Error, ValueError, TypeError) as error:
            raise translate(error) from error

    return wrapper
