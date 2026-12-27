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

목록과 검색 결과는 최신 날짜순입니다. 기본 목록은 20건이며 `-limit`으로 바꿀 수 있습니다. 검색은 `-from`, `-to`, `-category`, `-type`, `-q`, `-tag` 조건을 함께 사용할 수 있습니다.

### 월별 요약과 예산

```powershell
python -m budget_app summary -month 2025-01 -top 3
python -m budget_app budget set -month 2025-01 -amount 500000
python -m budget_app summary -month 2025-01
```

요약에는 총수입, 총지출, 잔액, 지출 카테고리 순위가 나옵니다. 예산이 있으면 지출 사용률을 표시하고 예산을 넘긴 경우 경고합니다.

### 카테고리 관리

```powershell
python -m budget_app category list
python -m budget_app category add
python -m budget_app category remove -name hobby
```

거래에서 사용 중인 카테고리는 삭제할 수 없습니다. 기본 카테고리는 `food`, `transport`, `rent`, `salary`, `education`, `health`, `shopping`, `etc`입니다.

### 거래 수정과 삭제

수정은 옵션 방식으로 고정했습니다. `--id`와 한 개 이상의 변경 옵션을 지정합니다. `-memo ""` 또는 `-tags ""`는 해당 값을 비웁니다.

```powershell
python -m budget_app update --id TX-000001 -amount 18000 -memo "저녁 식사"
python -m budget_app update --id TX-000001 -date 2025-01-16 -tags "meal,friend"
python -m budget_app delete --id TX-000001
```

존재하지 않는 ID는 원인과 확인 방법을 출력합니다.

### CSV 가져오기와 내보내기

```powershell
python -m budget_app import --from .\transactions.csv
python -m budget_app export --out .\january.csv -month 2025-01
python -m budget_app export --out .\week.csv -from 2025-01-01 -to 2025-01-07
```

가져오기는 각 행을 검증하고 유효한 행을 등록합니다. 건너뛴 행 수와 일부 오류 원인을 표시합니다. 내보내기는 월 또는 시작일과 종료일을 지정해야 합니다.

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
| `decorators.py` | 실행 시간을 기록하는 `@measure_time` 데코레이터 |

`@measure_time`은 월별 요약과 CSV 가져오기에 실제 적용되어 실행 시간을 표준 오류에 기록합니다. 명령이 정상 처리되면 종료 코드는 `0`, 사용자 입력이나 파일 처리 오류가 있으면 `0`이 아닌 값입니다. 오류 메시지에는 해결을 위한 짧은 안내가 포함됩니다.
