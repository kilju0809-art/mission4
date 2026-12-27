"""명령 실행에 공통으로 적용하는 데코레이터."""

from __future__ import annotations

import sys
import time
from functools import wraps
from typing import Callable, ParamSpec, TypeVar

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
