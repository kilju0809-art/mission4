# 나만의 용돈 기입장 프로그램

Python 표준 라이브러리만으로 만든 파일 기반 콘솔 가계부입니다. 거래 추가·조회·검색·수정·삭제, 월별 요약, 예산 경고, 카테고리 관리, CSV 가져오기와 내보내기를 지원합니다.

## 실행 환경과 시작

- Python 3.10 이상
- 외부 패키지 설치 불필요
- `mission4` 폴더에서 명령을 실행합니다.

```powershell
python -m budget_app -help
python -m budget_app add
```

모든 명령과 하위 명령은 `-help`로 도움말을 표시합니다. 저장 위치를 바꾸려면 `-data-dir`을 사용합니다. 이 옵션은 하위 명령 앞이나 뒤에 둘 수 있습니다.

```powershell
python -m budget_app -data-dir .\my-data list -limit 10
python -m budget_app list -limit 10 -data-dir .\my-data
```

## 저장 파일

기본 저장 폴더는 `mission4/data`입니다. 첫 실행 때 폴더와 아래 세 파일을 자동으로 만듭니다. 파일은 UTF-8 JSONL 형식이며 한 줄에 JSON 객체 하나를 저장합니다.

| 파일 | 저장 내용 |
| --- | --- |
| `transactions.jsonl` | 거래 ID, 타입, 날짜, 양수 금액, 카테고리, 메모, 태그 |
| `categories.jsonl` | 등록된 카테고리 이름. 비어 있는 첫 실행에는 기본 카테고리를 넣습니다. |
| `budgets.jsonl` | 월별 예산 월과 금액 |

거래 파일은 날짜 내림차순으로 유지됩니다. 목록과 검색은 JSONL 파일을 한 줄씩 읽는 제너레이터로 처리합니다. 거래 추가와 수정은 정렬된 스트림을 임시 파일에 병합한 뒤 `os.replace`로 교체하고, 삭제도 임시 파일을 사용합니다.

새 거래나 예산을 바꿀 때는 기존 저장 파일을 `<파일명>.bak`으로 먼저 보관합니다. 예를 들어 거래 파일을 고치기 직전의 내용은 `transactions.jsonl.bak`에 남습니다. 잘못된 파일 복구가 필요하면 프로그램을 종료한 뒤 해당 `.bak` 파일을 원래 파일명으로 복사하세요. 백업은 가장 최근 변경 직전 한 세대입니다.

PowerShell 복구 예시입니다. 프로그램을 종료하고 현재 파일을 보존한 뒤 백업을 복원합니다. 복원한 다음 목록 명령으로 JSONL을 읽을 수 있는지 확인하세요.

```powershell
Copy-Item .\data\transactions.jsonl .\data\transactions.jsonl.bad
Copy-Item .\data\transactions.jsonl.bak .\data\transactions.jsonl -Force
python -m budget_app list -limit 3
```

각 CLI 명령은 `.budget_app.lock` 파일로 저장 폴더를 잠급니다. 여러 터미널에서 동시에 실행하면 한 명령이 끝날 때까지 다음 명령이 기다리므로 서로의 변경을 덮어쓰는 일을 막습니다. Windows에서 잠금 대기가 10초 이상 지속되면 오류 안내 후 종료될 수 있으므로, 먼저 실행한 명령을 마친 뒤 재시도하세요. 프로세스가 종료되면 운영체제가 잠금을 해제합니다. 데이터 폴더는 개인 거래 정보이므로 `.gitignore`에서 Git 추적을 제외합니다.

### JSONL과 CSV를 비교한 선택 이유

| 형식 | 장점 | 주의점 |
| --- | --- | --- |
| JSONL | 한 줄이 독립된 JSON 객체라 제너레이터로 읽기 쉽고, 필드 구조를 보존하며, 손상된 행 위치를 찾기 쉽습니다. | 줄 중간의 필드 수정은 불가능해 수정·삭제 시 새 파일로 다시 씁니다. |
| CSV | 스프레드시트에서 바로 열고 다른 가계부와 교환하기 쉽습니다. | 태그 같은 여러 값은 문자열 규칙을 정해야 하고, 자료형과 중첩 구조를 직접 표현하기 어렵습니다. |

내부 보관과 스트리밍 조회에는 구조화 필드와 태그 배열을 보존할 수 있는 JSONL을 선택했습니다. 사람과 스프레드시트 사이의 자료 교환이나 다른 표 프로그램에 전달하는 목적이라면 CSV가 적합합니다. 이 프로그램은 저장에는 JSONL, 교환에는 CSV를 씁니다.

## 주요 명령

### 거래 추가, 목록, 검색

`add`는 날짜, 타입, 카테고리, 금액, 메모와 태그를 순서대로 묻습니다. 잘못된 필드는 다시 입력받고, 카테고리가 등록되어 있는지 확인합니다.

```powershell
python -m budget_app add
python -m budget_app list
python -m budget_app list -limit 3
python -m budget_app search -from 2025-01-01 -to 2025-01-31
python -m budget_app search -category food -type expense -q 점심 -tag meal
```

대화형 추가 입력과 출력 예시입니다.

```text
$ python -m budget_app add
날짜(YYYY-MM-DD): 2025-01-15
타입(income/expense): expense
카테고리: food
금액(양수 정수): 15000
메모(선택): 점심
태그(쉼표로 구분, 없으면 엔터): meal
[저장 완료] id=TX-000001
```

목록과 검색 결과는 최신 날짜순입니다. 기본 목록은 20건이며 `-limit`으로 바꿀 수 있습니다. 검색은 `-from`, `-to`, `-category`, `-type`, `-q`, `-tag` 조건을 함께 사용할 수 있습니다.

예를 들어 `python -m budget_app list -limit 2`는 저장된 최신 거래 두 건을 아래 형식으로 표시합니다.

```text
TX-000012 | 2025-01-16 | income  | salary | 3000000 | 월급
TX-000011 | 2025-01-15 | expense | food | 15000 | 점심
```

`python -m budget_app search -category food -type expense -q 점심 -tag meal`은 조건을 모두 만족하는 거래만 표시합니다.

```text
TX-000011 | 2025-01-15 | expense | food | 15000 | 점심
```

### 재실행 후에도 데이터 유지

첫 실행에서 거래를 저장한 다음 프로그램을 종료해도 JSONL 파일은 디스크에 남습니다. 새 터미널에서 같은 `mission4` 폴더와 같은 `-data-dir`로 다시 실행하면 저장한 ID가 그대로 조회됩니다.

```text
첫 실행: python -m budget_app add → [저장 완료] id=TX-000001
프로그램 종료
다시 실행: python -m budget_app list -limit 1
결과: TX-000001 | 2025-01-15 | expense | food | 15000 | 점심
```

다른 폴더를 지정했다면 재실행 때도 같은 `-data-dir`을 사용해야 해당 데이터가 열립니다.

### 월별 요약과 예산

```powershell
python -m budget_app summary -month 2025-01 -top 3
python -m budget_app budget set -month 2025-01 -amount 500000
python -m budget_app summary -month 2025-01
```

`budget set`은 월과 금액을 `budgets.jsonl`에 저장합니다. 같은 월을 다시 설정하면 그 월의 기존 행을 새 금액으로 교체해 월별 예산이 중복되지 않습니다. 거래는 `transactions.jsonl`에, 카테고리는 `categories.jsonl`에 각각 보관합니다.

요약에는 총수입, 총지출, 잔액, 지출 카테고리 순위가 나옵니다. 예산이 있으면 지출 사용률을 표시하고 예산을 넘긴 경우 경고합니다.

예시 데이터에서 수입 3,000,000원, 지출 215,000원, 예산 500,000원을 기록했다면 출력은 다음과 같습니다.

```text
총 수입: 3000000원
총 지출: 215000원
잔액: 2785000원
예산: 500000원 (사용률 43.0%)

지출 카테고리 TOP
1) rent 150000원
2) food 45000원
3) transport 20000원
```

지출이 500,000원을 넘으면 예산 사용률과 함께 `[예산 초과 경고]`가 표시됩니다. 해당 월에 거래가 없으면 `YYYY-MM: 데이터 없음`으로 분명히 안내합니다.

### 카테고리 관리

```powershell
python -m budget_app category list
python -m budget_app category add
python -m budget_app category remove -name hobby
```

거래에서 사용 중인 카테고리는 삭제할 수 없습니다. 기본 카테고리는 `food`, `transport`, `rent`, `salary`, `education`, `health`, `shopping`, `etc`입니다.

```text
$ python -m budget_app category add
카테고리명: hobby
[저장 완료] category=hobby

$ python -m budget_app category list
- education
- etc
- food
- health
- hobby
- rent
- salary
- shopping
- transport

$ python -m budget_app category remove -name hobby
[삭제 완료] category=hobby
```

거래가 사용하는 카테고리를 삭제하려 하면 해당 거래를 먼저 수정하거나 지우라는 메시지와 함께 종료 코드 `2`를 반환합니다.

```text
$ python -m budget_app category remove -name food
[오류] 'food' 카테고리를 사용하는 거래가 있어 삭제할 수 없습니다. 해당 거래를 수정하거나 삭제하세요.
```

### 거래 수정과 삭제

수정은 옵션 방식으로 고정했습니다. `--id`와 한 개 이상의 변경 옵션을 지정합니다. `-memo ""` 또는 `-tags ""`는 해당 값을 비웁니다.

```powershell
python -m budget_app update --id TX-000001 -amount 18000 -memo "저녁 식사"
python -m budget_app update --id TX-000001 -date 2025-01-16 -tags "meal,friend"
python -m budget_app delete --id TX-000001
```

존재하지 않는 ID는 원인과 확인 방법을 출력합니다.

```text
$ python -m budget_app update --id TX-000001 -amount 18000
[수정 완료] id=TX-000001
$ python -m budget_app delete --id TX-000001
[삭제 완료] id=TX-000001
$ python -m budget_app delete --id TX-999999
[오류] 거래 ID를 찾을 수 없습니다: TX-999999. list로 ID를 확인하세요.
```

### CSV 가져오기와 내보내기

```powershell
python -m budget_app import --from .\transactions.csv
python -m budget_app export --out .\january.csv -month 2025-01
python -m budget_app export --out .\week.csv -from 2025-01-01 -to 2025-01-07
```

가져오기는 각 행을 검증하고 유효한 행을 등록합니다. 건너뛴 행 수와 일부 오류 원인을 표시합니다. 내보내기는 월 또는 시작일과 종료일을 지정해야 합니다.

저장소의 `examples/import_transactions.csv`는 정상 거래 두 건과 미등록 카테고리 한 건을 포함합니다. 아래 예시는 비어 있는 `examples/demo-data` 폴더를 사용하므로 ID와 예상 내보내기 파일도 재현할 수 있습니다. 다음 명령은 유효한 두 행을 반영하고 나머지 한 행을 건너뜁니다.

```powershell
python -m budget_app import --from .\examples\import_transactions.csv -data-dir .\examples\demo-data
```

```text
[완료] imported=2, skipped=1
[건너뜀] 4행: 등록되지 않은 카테고리: hobby
```

실행 시간은 표준 오류에 `[실행시간] import_csv: 0.0012초`와 같은 형식으로 별도 표시되며 실제 값은 환경에 따라 달라집니다.

실행 시간은 환경에 따라 달라집니다. 두 유효 행을 처음 가져온 뒤 2025년 1월을 내보내면 `examples/expected_2025-01_export.csv`와 같은 헤더와 내역이 만들어집니다.

```powershell
python -m budget_app export --out .\export_2025-01.csv -month 2025-01 -data-dir .\examples\demo-data
```

### CSV 스키마

가져오기와 내보내기는 UTF-8, 헤더 포함 형식을 사용합니다. `tags`는 쉼표로 구분합니다.

| 열 | 필수 | 설명 |
| --- | --- | --- |
| `date` | 예 | `YYYY-MM-DD` |
| `type` | 예 | `income` 또는 `expense` |
| `category` | 예 | 먼저 등록한 카테고리 |
| `amount` | 예 | 1 이상의 정수 |
| `memo` | 아니요 | 메모 문자열 |
| `tags` | 아니요 | 쉼표로 구분한 태그 문자열 |

예시 헤더와 한 행입니다.

```csv
date,type,category,amount,memo,tags
2025-01-15,expense,food,15000,점심,meal
```

## 코드 구조

| 모듈 | 책임 |
| --- | --- |
| `models.py` | `Transaction` 데이터 클래스와 날짜·금액·카테고리 검증 |
| `storage.py` | JSONL 제너레이터, 카테고리·예산 저장, 임시 파일 교체 |
| `service.py` | 거래 추가·수정·삭제, 검색, 요약, CSV 입출력 |
| `cli.py` | 명령 옵션, 대화형 입력, 사용자 메시지와 종료 코드 |
| `decorators.py` | 실행 시간의 `@measure_time`, 오류 변환의 `@friendly_errors` 데코레이터 |

모듈의 함수 입출력 경계는 다음과 같습니다.

| 경계 | 입력 | 출력 또는 책임 |
| --- | --- | --- |
| CLI → service | argparse 값 또는 대화형 문자열 | 검증된 서비스 호출, 안내 메시지와 종료 코드 |
| service → models | 문자열과 정수 입력 | 검증된 `Transaction`, `Budget`, 요약값 또는 `AppError` |
| service → storage | 도메인 객체와 검색 조건 | 저장 결과, `Iterator[Transaction]`, 존재 여부 |
| storage → 파일 | dataclass를 변환한 JSON 객체 | UTF-8 JSONL을 줄 단위로 읽고 임시 파일로 교체 |

### 클래스 책임과 협력 범위

- `Transaction`은 한 거래의 유효한 값과 불변 데이터 구조를 표현합니다. 파일 경로나 CLI 입력을 직접 다루지 않습니다.
- `TransactionRepository`는 거래 JSONL의 스트리밍 조회, 날짜순 병합, ID 기반 재작성과 원자적 교체를 담당합니다. 수입·지출 정책은 판단하지 않습니다.
- `CategoryStore`와 `BudgetStore`는 각각 카테고리와 월 예산 파일의 읽기·저장 규칙을 담당합니다.
- `BudgetService`는 카테고리 존재 확인, 월 합계, 예산 사용률, 삭제 가능 여부처럼 여러 저장소가 필요한 업무 규칙을 조정합니다.
- `DataFiles`는 저장 폴더와 세 저장소, 프로세스 잠금을 준비합니다. `cli.py`는 저장 형식을 알지 않고 사용자 입력을 서비스 호출로 바꿉니다.

의존 흐름은 `cli.py → BudgetService → TransactionRepository / CategoryStore / BudgetStore`입니다. `Transaction`과 입력 검증 함수는 서비스와 저장소가 공유합니다. 파일 형식을 바꾸더라도 CLI의 프롬프트와 명령 구문은 저장소 계층과 분리되어 있습니다.

### 제너레이터의 메모리 사용

`iter_transactions()`는 JSONL을 한 줄 읽고 검증한 거래 한 건을 `yield`한 뒤 다음 줄로 이동합니다. `list`와 `search`는 결과 전체를 리스트에 쌓지 않고 출력하므로 거래 수가 늘어도 조회 중 메모리는 결과 건수에 비례해 증가하지 않습니다. 대략 행 하나가 250바이트인 파일 100,000건은 원문만 약 25MB입니다. 전체를 객체 리스트로 만들면 Python 객체와 문자열, 리스트 포인터가 추가되어 수십 MB를 더 사용할 수 있습니다. 제너레이터 경로는 파일 버퍼와 현재 거래 객체 정도를 유지합니다. 이 크기는 설명을 위한 추정치이며 실측 벤치마크 값은 아닙니다.

### 데코레이터와 타입 힌트

`@measure_time`은 업무 함수 결과를 바꾸지 않고 시작·종료 시각을 재서 표준 오류에 기록합니다. 월별 요약과 CSV 가져오기에 적용했습니다. `functools.wraps`로 원래 함수의 이름과 문서 정보를 보존하고, `ParamSpec`과 `TypeVar`로 감싼 함수의 매개변수와 반환 타입 관계를 유지합니다. 검증 오류 메시지는 입력을 받는 CLI에서 사용자가 바로 고칠 수 있도록 `AppError`와 함께 출력합니다. 시간 측정과 오류 안내의 책임을 나누어 업무 코드가 출력 문구를 직접 반복하지 않게 했습니다.

`@friendly_errors`는 서비스 계층 경계에 붙여 `OSError`, `csv.Error`, `ValueError`, `TypeError`를 공통 `AppError` 메시지로 바꿉니다. 이미 구체적인 안내를 가진 `AppError`는 그대로 전달해 날짜 오류처럼 필드별 힌트가 유지됩니다. 일반 함수뿐 아니라 제너레이터 함수도 감싸므로 오류가 `yield` 중 발생했을 때도 같은 규칙을 적용합니다. `add_transaction`, `iter_transactions`, `search`, `update_transaction`, `delete_transaction`, 카테고리 관리, 예산 설정, 요약, CSV 입출력에서 실제 사용합니다.

공통 처리는 다음 순서로 이어집니다.

1. `models.py`의 검증 함수가 날짜·금액·타입 오류를 구체적인 `AppError`로 만듭니다.
2. 서비스 메서드의 `@friendly_errors`가 예상 가능한 Python·파일·CSV 오류를 사용자 안내가 가능한 `AppError`로 정리합니다.
3. `cli.main()`이 `AppError`를 한 번 출력하고 종료 코드 `2`를 반환합니다.
4. `@measure_time`은 요약·가져오기 실행 시간을 별도로 표준 오류에 남깁니다.

그래서 각 서비스 메서드가 반복해서 같은 `try/except`와 오류 출력 코드를 작성하지 않습니다. 특정 필드 오류의 상세 메시지는 보존하고, 예상하지 못한 표준 라이브러리 오류는 공통 문구로 수렴합니다.

```python
def iter_transactions(self) -> Iterator[Transaction]: ...
def update(self, transaction_id: str,
           transform: Callable[[Transaction], Transaction]) -> Transaction | None: ...
def set_budget(self, month: str, amount: int | str) -> Budget: ...
def export_csv(self, output_path: Path, month: str | None = None,
               from_date: str | None = None, to_date: str | None = None) -> int: ...
```

첫 번째 힌트는 조회 결과가 거래 객체를 하나씩 내보내는 반복자임을 알려줍니다. 두 번째는 수정 함수가 거래를 받아 수정된 거래를 반환하고, ID가 없으면 `None`이라는 계약을 보여줍니다. `set_budget`의 `Budget` 반환은 저장한 월·금액을 알려주고, `export_csv`의 `int` 반환은 처리한 행 수를 나타냅니다. 편집기와 정적 분석기가 호출 실수를 더 일찍 찾도록 돕습니다.

### 오류 안내와 종료 코드

| 상황 | 사용자 안내 예시 | 종료 코드 |
| --- | --- | --- |
| 날짜 형식 오류 | `[오류] 날짜 형식이 올바르지 않습니다.` / YYYY-MM-DD 예시 | `2` |
| 등록되지 않은 카테고리 | 카테고리 확인 또는 `category add` 안내 | `2` |
| 거래 ID 없음 | ID 확인을 위해 `list` 안내 | `2` |
| 잘못된 명령 옵션 | argparse 사용법과 오류 위치 | `2` |
| 저장 파일 권한 또는 경로 오류 | 경로와 권한을 확인하라는 안내 | `2` |
| 예상하지 못한 내부 오류 | 오류 유형과 입력·저장 파일 확인 안내, 스택 트레이스 미출력 | `1` |
| 사용자가 입력 취소 | 취소 안내 | `130` |
| 정상 처리 | 완료 메시지 또는 목록 | `0` |

PowerShell에서 종료 코드를 직접 확인하는 예시입니다.

```powershell
python -m budget_app list -limit 1
$LASTEXITCODE  # 정상 실행이면 0
python -m budget_app summary -month 2025-13
$LASTEXITCODE  # 입력 검증 오류이면 2
```

사용자 입력과 파일 오류는 원인과 해결 힌트를 출력합니다. 예상하지 못한 내부 예외도 스택 트레이스 대신 오류 유형과 확인할 항목을 안내하고 종료 코드 `1`로 끝납니다.

### 확장성과 병목

| 작업 | 현재 비용 | 100,000건에서의 영향 |
| --- | --- | --- |
| `list` / `search` | 파일을 한 번 순회, O(n) 시간, O(1) 조회 메모리 | 최신순 파일을 선형으로 읽습니다. 전체 목록을 출력하면 화면 출력 시간이 더해집니다. |
| `summary` | 파일 한 번 순회, O(n) 시간, O(k) 메모리 | `k`는 그 달 지출 카테고리 수입니다. 거래마다 월을 검사합니다. |
| ID 발급 | 현재 ID 최대값을 찾으려고 O(n) 순회 | 추가 전 조회 패스가 한 번 발생합니다. |
| 거래 추가·수정·삭제 | 정렬 파일 병합 또는 재작성, O(n) 읽기와 쓰기 | 디스크 전체를 다시 기록하므로 쓰기가 조회보다 먼저 병목이 됩니다. |
| CSV 내보내기 | 파일 한 번 순회, O(n) 시간 | 대상 기간 밖의 행도 검사하지만 메모리는 일정하게 유지합니다. |

JSONL 행이 평균 250바이트라고 가정하면 100,000건의 거래 파일은 약 25MB입니다. 실제 크기는 메모와 태그 길이에 따라 달라집니다. 지금 구조는 순차 검색과 스트리밍 읽기에 적합하지만, 저장 건수가 커지면 ID 발급과 쓰기 재작성 비용이 증가합니다. 다음 단계는 날짜·카테고리별 오프셋 인덱스와 별도 ID 인덱스를 추가하거나 월별 파일로 나눠 전체 탐색과 재작성 범위를 줄이는 것입니다. 더 많은 동시 사용자와 복잡한 조건 검색이 필요하면 SQLite의 인덱스와 트랜잭션으로 옮기는 편이 적합합니다.

개선 우선순위는 다음과 같습니다. 먼저 ID→파일 위치와 날짜·카테고리→파일 위치 인덱스를 만들어 검색과 수정 대상을 빠르게 찾습니다. 그 뒤 100,000건 이상에서 재작성 시간이 실제 병목으로 확인되면 월별 JSONL 분할을 추가합니다. 여러 프로세스의 장기 동시 작업이 주 요구가 되면 인덱스를 직접 유지하는 대신 SQLite로 전환합니다.

### CSV 가져오기 실패와 복구

가져오기는 CSV 행을 위에서부터 검증합니다. 유효하지 않은 행은 줄 번호와 이유를 표시하고 건너뜁니다. 검증을 통과한 행은 한 묶음으로 임시 JSONL에 기록하고, 마지막 `os.replace`가 성공할 때 기존 파일을 한 번에 바꿉니다. 파일 읽기나 임시 파일 쓰기가 실패하면 원본 거래 파일은 유지됩니다.

부분 성공과 전체 롤백 기준은 다음과 같습니다.

- CSV 행의 날짜·타입·카테고리·금액 오류 — 해당 행만 건너뛰고 유효한 행은 저장합니다. 출력의 `imported`, `skipped`, 줄 번호 안내로 결과를 확인합니다.
- CSV를 열 수 없음, 인코딩·헤더 오류 — 전체 가져오기를 중단하며 거래 파일을 변경하지 않습니다.
- 임시 파일 기록이나 최종 교체 오류 — 새 파일을 적용하지 않고 기존 거래 파일을 유지합니다. 직전 버전은 `transactions.jsonl.bak`에 남습니다.
- 유효 행도 모두 취소해야 함 — 프로그램을 닫고 README의 백업 복구 명령으로 `transactions.jsonl.bak`을 복원합니다.

따라서 기본 정책은 잘못된 행을 제외한 부분 성공입니다. 파일 자체를 안전하게 저장하지 못하면 기존 거래 전체를 보존하는 롤백입니다.

`os.replace`는 파일 하나를 교체하는 동안 다른 프로세스가 반쯤 쓴 내용을 읽지 않게 합니다. 프로세스 잠금은 이 CLI를 사용하는 여러 실행의 변경이 겹치지 않도록 합니다. 잠금은 동일한 `-data-dir`을 사용하는 이 프로그램 인스턴스 사이에서 동작합니다. JSONL 파일을 외부 편집기나 다른 프로그램에서 동시에 바꾸면 잠금이 적용되지 않으므로, 편집 전 프로그램을 종료하고 편집 후 JSON 유효성을 확인해야 합니다. 백업 파일은 한 세대만 자동 보관합니다.

이 세 안전장치의 역할은 다릅니다. 백업은 교체 전 데이터를 복구할 수 있게 남깁니다. `.budget_app.lock`은 두 CLI 프로세스가 같은 파일을 동시에 갱신하지 않게 순서를 정합니다. 임시 파일과 `os.replace`는 독자가 부분 작성 파일을 보지 않도록 파일 교체 시점을 원자적으로 만듭니다. 세 장치는 함께 사용되지만 백업은 외부 편집기와의 충돌까지 자동 병합하지 않습니다.
