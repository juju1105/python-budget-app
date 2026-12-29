# 콘솔 가계부

수입과 지출을 기록하고 월별 예산을 관리하는 파일 기반 Python CLI입니다. [기능별 실행 예시](#기능별-실행-예시)를 참고하세요.

Python 3.10 이상과 표준 라이브러리만 사용합니다. 압축을 풀고 이 README가 있는 폴더에서 터미널을 여세요. 환경에 따라 `python3` 대신 `python`을 사용하세요.

[핵심 명령](#핵심-명령) · [재실행 확인](#재실행-확인) · [CSV 오류 처리](#csv-오류-처리) · [종료 코드](#종료-코드) · [구현 원리](#과제-목표와-구현-원리) · [성능 측정](#성능-측정)

## 번호 메뉴

`python3 -m budget_app`으로 메뉴를 열고 번호를 선택하세요. 작업이 끝나면 메뉴로 돌아옵니다. 0으로 종료합니다. 메뉴의 수정 화면은 입력한 항목만 update 옵션으로 전달합니다. 기존 명령어도 그대로 사용할 수 있습니다.

## 첫 거래

```sh
python3 -m budget_app -help
python3 -m budget_app add
```

날짜, 타입, 카테고리, 금액, 메모, 태그 순서로 한 줄씩 입력합니다. 마지막 두 항목은 엔터로 건너뛸 수 있습니다.

```text
2024-01-15
expense
food
15000
점심
meal,회사
```

저장 후 표시되는 ID는 수정과 삭제에 사용합니다. 날짜는 실제 달력 기준이며 금액은 쉼표 없는 양의 정수(원)입니다. 오류 시 안내를 확인하고 다시 실행하세요. 성공은 0, 실패는 0 이외의 종료 코드를 반환합니다.

## 핵심 명령

아래 표는 빈 장부에서 점심값 한 건을 등록하고, 금액을 수정해 내보낸 뒤 삭제하는 순서입니다. 각 명령 앞에 `python3 -m budget_app`을 붙이고 `TX-ID`는 첫 단계에서 받은 전체 ID로 바꾸세요. 실제 장부를 바꾸지 않도록 모든 명령에 같은 시연용 경로(예: `-data-dir ./demo-flow`)를 지정하세요.

| 순서 | 명령과 입력 | 확인할 결과 | 실행 코드 |
|---|---|---|---|
| 1. 추가 | `add`에 위의 여섯 값 입력 | `[저장 완료] id=TX-…` | [add](budget_app/cli.py#L158-L161) |
| 2. 목록 | `list -limit 1` | 같은 ID의 15,000원 거래 | [list](budget_app/cli.py#L162-L163) |
| 3. 검색 | `search -category food -q 점심 -tag meal` | 세 조건을 만족하는 한 건 | [search](budget_app/cli.py#L164-L166) |
| 4. 수정 | `update -id TX-ID -amount 13000` | ID는 유지하고 금액만 변경 | [update](budget_app/cli.py#L167-L170) |
| 5. 요약 | `summary -month 2024-01 -top 1` | 총 지출 13,000원, 1위 food | [summary](budget_app/cli.py#L186-L188) |
| 6. 내보내기 | `export -month 2024-01 -out lunch.csv` | 헤더와 금액 13000인 한 행 | [export](budget_app/cli.py#L189-L191) |
| 7. 삭제 | `delete -id TX-ID` 후 `list` | 데이터 없음 | [delete](budget_app/cli.py#L167-L170) |
| 8. 가져오기 | `import -from lunch.csv` | 새 ID로 한 건 등록 | [import](budget_app/cli.py#L192-L204) |

## 재실행 확인

macOS 또는 Linux에서 아래 명령을 순서대로 실행하면 임시 폴더에만 시연 데이터가 저장됩니다. 각 명령은 새 Python 프로세스에서 실행됩니다. ID는 실행할 때마다 달라집니다.

```sh
D=$(mktemp -d)
printf '2024-01-15\nexpense\nfood\n15000\n점심\nmeal,회사\n' | python3 -m budget_app -data-dir "$D" add
python3 -m budget_app -data-dir "$D" list -limit 1
python3 -m budget_app -data-dir "$D" search -q 점심
```

**실제 실행 결과** (입력 안내와 표 머리글 생략)

```text
add     [저장 완료] id=TX-4a56860aee6e41daa5d01dc577b3e5c9
list    TX-4a56860aee6e41daa5d01dc577b3e5c9 | 2024-01-15 | expense | food         | 15000      | 점심             | meal,회사
search  TX-4a56860aee6e41daa5d01dc577b3e5c9 | 2024-01-15 | expense | food         | 15000      | 점심             | meal,회사
```

세 명령에서 ID와 거래 내용이 같습니다. 새 터미널에서 이어서 실행하려면 `echo "$D"`로 확인한 폴더 경로를 다시 지정하세요. [재실행 테스트](test_budget.py)에서도 독립 프로세스 간 거래 ID와 예산을 비교합니다.

### 어떤 파일을 다시 읽는가

아래 표의 각 행에서 저장 명령이 끝난 뒤 **같은 `-data-dir`**으로 조회 명령을 새로 실행합니다. [자동 검증](test_budget.py#L219)은 네 파일의 JSON 값을 직접 확인한 뒤 별도 Python 프로세스에서 다시 조회합니다.

| 저장 명령 | 저장 파일 | 재실행 명령 | 비교할 값 |
|---|---|---|---|
| `category add -name cafe` | `categories.jsonl` | `category list` | 이름 cafe |
| `add` | `transactions.jsonl` | `search -category cafe` | 거래 ID와 금액 |
| `budget set -month 2024-01 -amount 14000` | `budgets.jsonl` | `budget get -month 2024-01` | 2024년 1월 예산 14,000원 |
| `repeat add` | `rules.jsonl` | `repeat list` | 규칙 ID |

```sh
python3 -m unittest -v test_budget.ConsoleTests.test_four_files_across_processes
```

### 예산과 카테고리 보호 확인

처음에 만든 임시 장부 `$D`에서 확인합니다. [budget set](budget_app/service.py#L95-L98)은 월과 금액을 검증해 `budgets.jsonl`에 저장합니다. 다음 실행에서 [Repository](budget_app/storage.py#L60-L62)가 월별 예산을 읽습니다. [budget get](budget_app/cli.py#L179-L185)은 해당 월의 금액을 보여 주고 [summary](budget_app/service.py#L112-L116)는 같은 값을 지출과 비교합니다. 사용률은 **총지출 ÷ 예산 × 100**을 소수 첫째 자리로 반올림합니다. 경고는 지출이 예산을 초과할 때만 표시합니다.

```console
$ python3 -m budget_app -data-dir "$D" budget set -month 2024-01 -amount 14000
[저장 완료] 2024-01 예산 14000 원
$ python3 -m budget_app -data-dir "$D" summary -month 2024-01 -top 1
총 수입 0원 | 총 지출 15000원 | 잔액 -15000원
예산 14000원 (사용률 107.1%)
[경고] 예산 초과 1000원
지출 TOP 1
1) food 15000원
$ python3 -m budget_app -data-dir "$D" category remove -name food
[오류] 거래 또는 반복 규칙에서 사용 중인 카테고리입니다
[힌트] search -category 이름 및 repeat list로 참조 내역을 확인하세요
$ python3 -m budget_app -data-dir "$D" export -out "$D/january.csv" -month 2024-01
[완료] $D/january.csv (1건)
```

**[카테고리 삭제 기준](budget_app/service.py#L52-L71)** — 등록된 이름인지 확인하고 마지막 한 개는 보호합니다. 그다음 거래와 반복 규칙에서 참조를 하나라도 찾으면 삭제를 거부합니다. 예를 들어 `search -category food`에 결과가 없어도 `repeat list`에 food 규칙이 있으면 삭제할 수 없습니다.

## 명령 예시

모든 명령과 하위 명령에 `-help`를 붙일 수 있습니다. `-limit`과 `--limit`처럼 긴 옵션은 하이픈 한 개와 두 개 모두 지원합니다. 저장 폴더는 현재 작업 폴더 기준 `./data`입니다. 별도 장부는 매번 같은 경로를 지정하세요.

```sh
python3 -m budget_app -data-dir ./family list
python3 -m budget_app list -limit 10
python3 -m budget_app search -from 2024-01-01 -to 2024-01-31 -category food -type expense -q 점심 -tag meal
python3 -m budget_app category add
python3 -m budget_app category list
python3 -m budget_app category remove -name 교육
python3 -m budget_app budget set -month 2024-01 -amount 500000
python3 -m budget_app budget get -month 2024-01
python3 -m budget_app summary -month 2024-01 -top 3
```

- 목록은 기본 20건입니다. 검색 조건은 모두 동시에 적용하며 양 끝 날짜를 포함합니다. 메모는 대소문자를 무시한 부분 검색, 태그는 개별 태그 일치 검색입니다.
- 카테고리 추가·삭제는 이름을 묻습니다. `-name`으로도 지정할 수 있습니다. 사용 중인 카테고리와 마지막 한 개는 삭제할 수 없습니다.
- 월 요약은 수입, 지출, 잔액과 지출 상위 카테고리(기본 5개)를 표시합니다. 예산이 있으면 사용률과 초과 시 경고도 표시합니다.

### 거래 수정과 삭제

수정은 **옵션 방식**입니다. TX-ID를 실제 전체 ID로 바꾸세요. 지정한 필드만 바뀝니다. 메모와 태그는 빈 문자열로 지웁니다.

```sh
python3 -m budget_app update -id TX-ID -date 2024-01-16 -type expense -category food -amount 13000 -memo "저녁 식사" -tags "meal,회사"
python3 -m budget_app update -id TX-ID -memo "" -tags ""
python3 -m budget_app delete -id TX-ID
```

### CSV 교환

```sh
python3 -m budget_app export -out january.csv -month 2024-01
python3 -m budget_app export -out week.csv -from 2024-01-01 -to 2024-01-07
python3 -m budget_app -data-dir ./copy import -from january.csv
```

내보내기는 월 또는 시작일·종료일 한 쌍을 지정합니다. 기존 파일을 덮어쓰지 않습니다. CSV는 UTF-8, 헤더 필수입니다. 쉼표가 든 값은 큰따옴표로 감쌉니다.

| 열 | 필수 | 값 |
|---|---|---|
| date | 예 | YYYY-MM-DD |
| type | 예 | income 또는 expense |
| category | 예 | 대상 장부에 등록된 이름 |
| amount | 예 | 양의 정수 |
| memo | 아니요 | 문자열 |
| tags | 아니요 | 쉼표로 구분한 태그 |

```csv
date,type,category,amount,memo,tags
2024-01-15,expense,food,15000,점심,"meal,회사"
2024-01-25,income,salary,3000000,월급,
```

가져올 때 선택 열은 헤더에서 생략하거나 값을 비워 두세요. 추가 열과 중복 열은 허용하지 않습니다. 기본 모드에서는 오류가 하나라도 있으면 전체 등록을 취소합니다. **가져올 때마다 새 ID를 발급하므로 같은 파일을 다시 가져오면 거래가 중복됩니다.** 사용자 정의 카테고리는 먼저 등록하세요.

[공통 열 정의 FIELDS](budget_app/service.py#L14)를 읽기와 쓰기에 함께 사용합니다. 입력은 열 순서와 관계없이 헤더 이름으로 연결하고 각 행의 열 수가 헤더와 맞는지 검사합니다. 출력은 항상 위 표의 여섯 열 순서입니다.

| 코드 위치 | 역할 |
|---|---|
| [Ledger.csv_rows](budget_app/service.py#L147-L166) | `csv.DictReader`로 읽어 행별 검증과 성공·실패 집계를 수행합니다. |
| [Ledger.load](budget_app/service.py#L168-L202) | 전체 취소 여부를 결정하고, 유효한 거래만 정렬해 기존 장부와 병합합니다. |
| [Ledger.export](budget_app/service.py#L135-L145) | `csv.DictWriter`로 헤더를 기록하고 검색된 거래만 한 행씩 씁니다. |

### CSV 오류 처리

예를 들어 아래 데이터를 UTF-8로 저장한 `mixed.csv`에는 정상 거래 2건과 금액이 0인 거래 1건이 있습니다.

```csv
date,type,category,amount
2024-01-15,expense,food,15000
2024-01-16,expense,food,0
2024-01-20,income,salary,3000000
```

헤더를 1행으로 계산하므로 **3행의 금액 0**이 문제입니다. 두 모드 모두 표준 오류에 `[오류] CSV 3행: 금액과 개수는 0보다 큰 정수여야 합니다`와 입력 힌트를 표시합니다.

| 실행 방법 | 3행 오류 발생 시 저장 결과 | 안전한 재시도 |
|---|---|---|
| `python3 -m budget_app import -from mixed.csv` | 전체 취소 · `imported=0, valid=2, failed=1` · 종료 1 | 3행을 고치고 전체 파일을 다시 등록 |
| `python3 -m budget_app import -from mixed.csv -partial` | 2·4행 저장 · `imported=2, skipped=1` · 종료 3 | **헤더와 수정한 3행만** 새 파일에 넣어 등록 |

번호 메뉴 9번에서는 엔터로 기본 정책을 선택하고, `y`로 정상 행만 저장합니다. [행별 보고](budget_app/cli.py#L37-L38)와 [최종 집계](budget_app/cli.py#L192-L204)는 각각 오류 위치와 실제 저장 건수를 알려 줍니다.

- 열 수 불일치, 잘못된 날짜·타입·금액, 미등록 카테고리는 개별 행의 오류입니다. 여러 줄 메모는 해당 레코드의 마지막 물리 행 번호로 표시합니다.
- 정상 행이 하나도 없고 오류가 있으면 부분 모드에서도 저장하지 않고 1로 종료합니다. 헤더만 있는 파일은 0건 성공입니다.
- 헤더 오류, UTF-8 해독 실패, 따옴표가 닫히지 않아 행을 구분할 수 없는 경우 두 모드 모두 중단합니다. 정상 행도 전체 입력을 확인한 뒤 한 번에 반영합니다.

### 반복 내역과 백업

```sh
python3 -m budget_app repeat add
python3 -m budget_app repeat list
python3 -m budget_app repeat run -month 2024-02
python3 -m budget_app repeat remove -id TX-ID
python3 -m budget_app backup
```

첫 적용일과 거래 정보를 입력해 월 반복 규칙을 등록합니다. 원하는 달에 run을 실행하면 해당 월의 거래가 자동 생성됩니다. 첫 적용일 이전 달은 건너뛰며, 31일이 없는 달 등은 말일을 사용합니다. 규칙 ID와 적용 월이 같은 거래가 남아 있으면 건너뜁니다. 삭제 후 다시 실행하면 재생성됩니다. 규칙을 삭제해도 이미 만든 거래는 유지됩니다.

백업은 저장 폴더에 날짜와 시각이 붙은 ZIP으로 생성됩니다. 복구하려면 새 폴더에 압축을 풀고 그 폴더를 `-data-dir`로 지정해 목록과 요약을 확인하세요. 장부와 백업은 암호화되지 않으므로 접근 권한에 주의하세요.

## 종료 코드

단일 명령을 실행한 직후 macOS와 Linux에서 `echo $?`로 확인할 수 있습니다. 처리 결과는 표준 출력(stdout), 오류와 해결 힌트는 표준 오류(stderr)에 표시됩니다.

| 코드 | 의미 | 실행 예시 (앞에 `python3 -m budget_app` 추가) |
|---|---|---|
| 0 | 정상 종료, 빈 검색 결과 포함 | `list -limit 1` |
| 1 | 검증·파일 오류, CSV 전체 취소 | `list -limit 0` |
| 2 | 명령 구문 오류 | `delete`에서 필수 `-id` 누락 |
| 3 | CSV 일부 저장 | 위 예시 파일로 `import -from mixed.csv -partial` 실행 |
| 130 | 단일 명령 입력 중단 | `add` 입력 중 Ctrl+C 또는 EOF |

```console
$ python3 -m budget_app -help > /dev/null
$ echo $?
0
$ python3 -m budget_app list -limit 0
[오류] 금액과 개수는 0보다 큰 정수여야 합니다
[힌트] 쉼표나 단위 없이 입력하세요 (예: 15000)
$ echo $?
1
```

[예외 처리](budget_app/cli.py#L33-L53)는 입력 중단을 먼저 처리한 뒤 일반 `Exception`을 포착합니다. 이때 스택트레이스 출력 없이 원인과 힌트만 stderr로 보냅니다. `SystemExit`은 이 범위 밖이므로 argparse의 2와 부분 저장의 3은 그대로 전달됩니다. [자동 테스트](test_budget.py#L105-L113)는 새 프로세스의 종료 코드와 stderr에 `Traceback`이 없는지 확인합니다.

번호 메뉴는 한 작업이 실패해도 다음 선택을 받습니다. 메뉴에서 0을 선택하거나 메뉴 입력을 중단하면 정상 종료합니다.

## 저장 방식과 구조

첫 실행에 UTF-8 JSONL 파일을 자동 생성합니다. 각 줄은 JSON 객체 하나입니다.

| 파일 | 내용 |
|---|---|
| transactions.jsonl | id, date, type, category, amount, memo, tags, occurrence(반복 생성 키) |
| categories.jsonl | name. 비어 있으면 food, transport, rent, salary, etc 생성 |
| budgets.jsonl | month, amount |
| rules.jsonl | 거래와 같은 구조의 반복 규칙. date는 첫 적용일 |

### 내부 저장은 JSONL, 파일 교환은 CSV를 사용하는 이유

거래 ID와 금액 타입을 보존하며 한 줄씩 읽기 위해 장부에는 JSONL을, 다른 프로그램과 표를 주고받기 위해 내보내기와 가져오기에는 CSV를 사용합니다.

| 선택 기준 | JSONL | CSV |
|---|---|---|
| 구조와 타입 | 객체마다 키가 있고 숫자와 문자열을 구분합니다. 키가 반복되어 용량이 커질 수 있습니다. | 헤더를 한 번만 써서 같은 열이 반복되는 표에 간결합니다. 읽은 금액은 문자열이므로 정수 변환이 필요합니다. |
| 필드 변경 | 기존 행에 새 선택 필드가 없어도 모델 기본값을 적용할 수 있습니다. | 열을 바꾸면 헤더와 각 행의 대응을 맞춰야 합니다. |
| 스트리밍과 오류 위치 | 한 물리 줄이 한 거래입니다. 잘못된 줄의 번호를 바로 찾을 수 있습니다. | 행별 스트리밍이 가능합니다. 메모에 쉼표나 줄바꿈이 들어가면 따옴표 규칙을 해석하는 CSV 파서가 필요합니다. |
| 사용처 | ID와 반복 생성 키까지 보존해 장부를 다시 열거나 복구할 때 적합합니다. | 스프레드시트에서 확인하기 쉽고 다른 앱과 정해진 여섯 열을 교환하는 데 적합합니다. |

예를 들어 내부 거래에는 `"amount": 15000`과 `"occurrence": ""`를 함께 저장합니다. CSV에는 반복 생성 키와 ID를 내보내지 않습니다. **다른 앱에서 볼 때는 CSV, 장부 전체를 복구할 때는 ZIP 백업**을 사용하세요.

### 수정·삭제 중 파일 보호

[수정과 삭제](budget_app/service.py#L40-L50)는 먼저 ID를 찾습니다. 없으면 저장 전에 중단합니다. 있으면 다음과 같이 새 파일의 내용을 결정합니다.

| 작업 | 임시 파일에 기록할 내용 | 교체 후 결과 |
|---|---|---|
| 수정 | 대상 ID를 제외한 나머지와 검증한 수정본을 날짜순으로 병합 | 기존 ID 한 건의 값만 변경 |
| 삭제 | 대상 ID를 제외한 나머지만 기록 | 해당 ID만 사라짐 |

원본을 먼저 비우면 쓰다가 중단됐을 때 이전 거래까지 잃을 수 있습니다. [atomic](budget_app/storage.py#L14-L29)은 같은 폴더에 임시 파일을 만들고 `flush`와 `fsync`를 마친 다음 `os.replace`로 대상 파일 하나를 교체합니다. 삭제도 해당 ID만 뺀 새 파일을 만드는 방식입니다. 교체 전 쓰기나 교체 자체가 실패하면 원본은 그대로이며 `finally`에서 임시 파일 정리를 시도합니다. 정리 권한까지 없다면 임시 파일이 남을 수 있습니다.

저장 폴더의 `.lock`으로 같은 장부의 동시 실행을 직렬화합니다. 원자적 교체의 보장 범위는 파일 하나입니다. 여러 파일을 함께 복구하려면 백업을 사용하세요.

## 과제 목표와 구현 원리

### 1. 거래를 저장하고 다시 사용하는 과정

점심값 15,000원을 등록하면 거래 ID가 생기고 `transactions.jsonl`에 JSON 한 줄로 저장됩니다. 프로그램을 종료해도 파일은 남습니다. 다음 실행에서 같은 저장 폴더를 지정하면 이전 거래를 읽을 수 있습니다.

| 작업 | 명령 | [Ledger](budget_app/service.py)에서 하는 일 |
|---|---|---|
| 생성(Create) | `add` | `make`로 입력을 검증하고 `insert`로 날짜 순서에 맞춰 병합합니다. |
| 조회(Read) | `list`, `search` | 목록은 저장소에서 바로 읽습니다. 검색은 조건을 통과한 거래만 전달합니다. |
| 수정(Update) | `update` | `change`가 ID로 원본을 찾고 지정한 값만 바꿔 다시 정렬합니다. |
| 삭제(Delete) | `delete` | `change`가 해당 ID를 제외한 거래를 저장합니다. |

`summary`는 해당 월의 수입을 더하고 지출은 카테고리별로 더합니다. `export`는 검색 결과를 CSV로 쓰고, `import`는 CSV 전체의 검증과 정렬이 끝난 뒤 기존 거래와 병합합니다. 변경 내용을 임시 파일에 먼저 기록하므로 교체 전에 실패하면 기존 파일이 남습니다.

### 2. 점심값 한 건이 거치는 네 계층

| 계층 | 입력 → 출력 | 맡는 상태와 책임 |
|---|---|---|
| [CLI](budget_app/cli.py) | 명령·키보드 입력 → 표·힌트·종료 코드 | 현재 메뉴와 옵션 |
| [서비스](budget_app/service.py) | 거래·검색 조건 → 처리 결과·합계 | 정렬, 집계, 중복 검사 |
| [모델](budget_app/models.py) | 필드 값 → 거래 한 건 | 불변 필드와 유효성 검사 |
| [저장소](budget_app/storage.py) | JSONL ↔ 거래 객체 | 파일 경로, 카테고리·예산, 안전한 기록 |

**Transaction은 한 건을 표현하고 Ledger는 여러 건을 처리합니다.** 예를 들어 `Transaction.validate`는 점심값이 양수인지 확인하고, `Ledger.summary`는 여러 거래를 읽어 월 지출을 계산합니다.

호출 방향은 **CLI → Ledger → Repository**입니다. CLI가 `Ledger(Repository(root))`로 저장소를 전달하고, `Ledger.insert`는 `repo.records()`로 기존 거래를 읽어 `repo.write(...)`에 병합 결과를 넘깁니다.

### 3. 10만 건에서 최근 3건만 읽는 방법

[저장소의 records](budget_app/storage.py)는 각 행을 거래로 변환하고 검증한 뒤 `yield tx`에서 한 건을 전달하고 멈춥니다. 호출자가 다음 건을 요청하면 멈춘 위치에서 이어서 실행합니다. 목록에서는 다음 코드로 요청 수를 제한합니다.

```python
table(islice(repo.records(), positive(a.limit)))
```

파일에 최신 날짜가 먼저 오므로 `list -limit 3`은 최대 세 거래만 변환합니다. 반면 월별 요약은 파일 끝까지 읽을 수 있습니다. 이때도 거래 전체를 목록으로 모으지 않고 수입 합계와 카테고리별 지출 합계만 유지합니다. 날짜 순서를 유지하는 대가로 거래 추가·수정·삭제 시 파일 전체를 다시 씁니다.

| 작업 | 메모리에 유지하는 범위 | 확인 방법 |
|---|---|---|
| 목록·검색 | 한 건씩 검증하고 전달합니다. 목록은 N건에서 멈춥니다. | [테스트](test_budget.py#L188-L194)에서 잘못된 두 번째 행은 `-limit 1`일 때 읽지 않습니다. |
| 월별 집계 | 현재 거래와 수입 합계, 카테고리별 합계 | 거래 수 대신 카테고리 수에 따라 합계 저장 공간이 늘어납니다. |
| CSV 등록 | 한 번에 1,000건씩 정렬하고 임시 파일 이름은 별도 보관합니다. 병합 시 최대 16개 입력 파일에서 다음 후보를 읽습니다. | [배치와 병합 코드](budget_app/service.py#L175-L201) · [최대 RSS 실측](#성능-측정) |

### 4. 예외 처리 데코레이터를 둔 이유

[CLI](budget_app/cli.py)의 실행 진입점에서 공통 오류 처리를 적용합니다.

```python
@handle_errors
def main() -> None:
    # 명령 해석과 실행
    ...
```

`@handle_errors`는 `main = handle_errors(main)`과 같은 의미입니다. 단일 명령에서 금액 0을 입력하면 검증 함수가 오류를 발생시키고, 감싸고 있는 함수가 원인과 힌트를 출력한 뒤 1을 반환합니다. 성공하면 0을 반환합니다. [진입 모듈](budget_app/__main__.py)의 `raise SystemExit(main())`이 이 값을 종료 코드로 전달합니다.

**담당 범위**는 일반 예외·입력 중단을 공통 형식으로 안내하고 종료 코드로 바꾸는 일입니다. [메뉴](budget_app/cli.py#L304-L316)는 같은 `show_error`를 사용한 뒤 다음 선택을 받습니다.

**별도로 처리하는 기능**은 모델·서비스의 입력 검증, argparse의 구문 검사, CSV 부분 저장 집계입니다. 데코레이터는 거래 내용을 로그 파일에 남기거나 시간을 측정하지 않습니다. 실행 시간은 [benchmark.py](benchmark.py)에서만 측정합니다.

### 5. 타입 힌트로 입력과 결과를 구분하는 방법

[Ledger.make](budget_app/service.py)의 실제 함수 선언과 변환 코드입니다.

```python
def make(self, fields: dict[str, str], old: Transaction | None = None) -> Transaction:
    data = asdict(old) if old else {"id": new_id()}
    data.update(fields)
    data["amount"] = positive(data["amount"])
    # 이후 태그 정리, 거래 생성, 검증 및 반환
    ...
```

`fields`는 키와 값이 문자열인 사전입니다. 추가할 때는 `old`를 생략하고 수정할 때는 기존 거래를 전달합니다. 결과가 `Transaction`이라는 사실을 알면 호출자는 `tx.id`와 `tx.amount`를 사용할 수 있습니다. 정적 검사 도구는 여기에 거래 대신 문자열을 전달하는 실수를 실행 전에 찾을 수 있습니다.

타입 힌트만으로는 금액이 양수인지 알 수 없습니다. `"15000"`을 정수로 바꾸고 `"0"`을 거부하는 일은 실행 중 `positive`가 담당합니다.

예를 들어 아래 첫 호출은 `old`에 문자열을 전달하므로 정적 타입 검사에서 인자 타입 불일치로 표시됩니다. 두 번째 호출은 타입은 맞지만 실제 금액 검증에서 실패합니다.

```python
# ledger는 Ledger 인스턴스, tx는 기존 Transaction 객체
ledger.make({"amount": "15000"}, old="TX-123")  # 잘못된 타입
ledger.make({"amount": 15000}, old=tx)          # fields의 값은 str이어야 함
amount: int = ledger.make({"amount": "15000"}, old=tx)  # 반환값은 Transaction
ledger.make({"amount": "0"}, old=tx)            # 실행 중 ValidationError
ledger.make({"amount": "15000"}, old=tx)        # 정상, 정수 금액의 거래 반환
```

함수 선언만으로 입력 사전의 값과 결과 타입을 알 수 있습니다. 정적 검사기는 위 예시의 잘못된 `old` 인자, 정수로 넘긴 사전 값, 잘못된 반환값 대입을 지적할 수 있습니다. 금액이 필요하면 `ledger.make(...).amount`를 사용합니다.

## 성능 측정

macOS arm64, Python 3.13.3에서 [benchmark.py](benchmark.py)로 측정했습니다. 각 작업을 새 Python 프로세스에서 세 번 실행한 **경과 시간 중앙값과 프로세스별 최대 RSS의 중앙값**입니다. RSS는 Python 런타임을 포함한 실제 상주 메모리입니다. 시간에는 프로세스 시작과 파일 입출력을 포함하고 시연 CSV 생성 시간은 제외했습니다.

| 작업 | 1만 건 시간 | 1만 건 최대 RSS | 10만 건 시간 | 10만 건 최대 RSS |
|---|---:|---:|---:|---:|
| 빈 장부로 CSV 가져오기 | 0.198초 | 24.16 MiB | 2.305초 | 24.25 MiB |
| 최신 20건 조회 | 0.041초 | 22.36 MiB | 0.042초 | 22.38 MiB |
| 월별 요약 | 0.076초 | 22.30 MiB | 0.408초 | 22.34 MiB |
| 월 전체 CSV 내보내기 | 0.100초 | 22.45 MiB | 0.655초 | 22.45 MiB |
| 첫 거래 금액 수정 | 0.109초 | 22.47 MiB | 0.736초 | 22.47 MiB |

**재현 방법** — macOS 또는 Linux에서 아래 명령을 실행합니다. 임시 장부에 2024년 1월 1~28일을 순환하는 1,000원짜리 식비 거래를 생성합니다. 각 실행에서 가져온 건수, 목록 길이, 지출 합계, 내보낸 건수와 수정 결과를 확인합니다. 측정값은 장치, 파일 캐시, 메모 길이와 카테고리 수에 따라 달라집니다.

```sh
python3 benchmark.py --rows 10000 --repeats 3
python3 benchmark.py --rows 100000 --repeats 3
```

### 병목과 개선책

| 작업 | 병목 | 현재 적용한 방식 | 남는 비용 또는 추가 개선 방향 |
|---|---|---|---|
| 최근 목록 | 매번 전체 정렬 시 불필요한 읽기 | 저장할 때 최신순 유지, 조회 시 `islice`로 제한 | 쓰기 시 정렬 순서를 유지해야 함 |
| CSV 가져오기 | 전체 정렬의 메모리 부담과 중간 파일 재작성 | 1,000건씩 정렬하고 16개씩 병합. 10만 건은 정렬 파일 100개 → 중간 파일 7개 → 장부 반영 | 임시 디스크 공간 필요 |
| 수정·삭제 | 첫 거래를 찾아도 전체 파일 재작성 | 기존 거래를 한 건씩 읽어 임시 파일에 쓰고 한 번만 교체 | 수정이 빈번하면 월별 파일 분할 검토. 현재는 단일 거래 파일 |
| 요약·내보내기 | 대상 거래를 모두 확인해야 함 | 한 건씩 집계하거나 CSV에 즉시 기록 | 같은 월의 반복 조회가 많으면 월별 색인 검토 |

## 테스트

`python3 -m unittest -v`로 임시 장부에서 CRUD, 검색, 예산, CSV 병합과 실패 시 원본 보존, 반복 생성, 백업을 검사합니다.

## 기능별 실행 예시

아래 화면은 별도 시연 장부에서 촬영한 초기 버전입니다. 이후 오류 힌트와 테스트를 보강했습니다. 최신 예외 처리 코드는 [cli.py](budget_app/cli.py)에서 확인할 수 있습니다. 화면의 `b`는 `python3 -m budget_app -data-dir "$D"`를 실행하는 셸 함수입니다. `$D`는 시연 장부 폴더, `$TX`는 수정·삭제할 거래 ID입니다.

### 01. 검색 명령 도움말

`search -help`로 기간, 거래 유형, 카테고리, 메모, 태그 검색 옵션을 확인할 수 있습니다.

<img src="docs/screenshots/01-menu.png" alt="검색 명령 도움말" width="661">

### 02. 카테고리 등록

직접 만든 카테고리도 거래에 사용할 수 있습니다.

<img src="docs/screenshots/02-category.png" alt="카테고리 등록" width="252">

### 03. 대화형 거래 추가

입력한 거래를 저장하고 고유 ID를 발급합니다.

<img src="docs/screenshots/03-add.png" alt="대화형 거래 추가" width="485">

### 04. CSV 일괄 등록

헤더가 있는 UTF-8 CSV를 읽고 등록 건수를 표시합니다.

<img src="docs/screenshots/04-import.png" alt="CSV 일괄 등록" width="262">

### 05. 최신순 목록과 출력 정렬

날짜 내림차순으로 표시하고 조회 건수를 제한합니다. 한글과 영문의 표시 폭을 반영해 열을 맞춥니다.

<img src="docs/screenshots/05-list.png" alt="최신순 목록과 출력 정렬" width="817">

### 06. 조건 검색

기간, 카테고리, 타입, 메모, 태그를 동시에 적용합니다.

<img src="docs/screenshots/06-search.png" alt="조건 검색" width="816">

### 07. 월 예산과 지출 순위

1월 지출은 35,000원으로 예산 30,000원의 116.7%입니다. 초과 금액 5,000원이 경고로 표시됩니다.

<img src="docs/screenshots/07-budget.png" alt="월 예산과 지출 순위" width="461">

### 08. CSV 내보내기

월 또는 날짜 구간을 선택해 내보내며 쉼표가 든 태그도 보존합니다.

<img src="docs/screenshots/08-export.png" alt="CSV 내보내기" width="538">

### 09. 거래 수정

03번에서 등록한 거래의 ID를 유지하면서 금액을 15,000원에서 13,000원으로, 메모를 점심에서 저녁으로 수정했습니다.

<img src="docs/screenshots/09-update.png" alt="거래 수정" width="816">

### 10. 입력 검증과 오류 종료

잘못된 날짜와 금액을 거부하고 기존 거래를 유지합니다.

<img src="docs/screenshots/10-errors.png" alt="입력 검증과 오류 종료" width="817">

### 11. 삭제와 참조 보호

사용 중인 카테고리는 삭제를 막습니다. 거래를 삭제한 뒤에는 해당 카테고리를 제거할 수 있습니다.

<img src="docs/screenshots/11-delete.png" alt="삭제와 참조 보호" width="665">

### 12. 반복 내역 생성

1월 31일에 시작한 월세 규칙을 2024년 2월에 적용하면 해당 월의 마지막 날인 2월 29일에 거래가 생성됩니다.

<img src="docs/screenshots/12-repeat.png" alt="반복 내역 생성" width="821">

### 13. 영구 저장과 백업

거래, 카테고리, 예산, 반복 규칙을 별도 JSONL 파일에 저장하고 ZIP으로 백업합니다.

<img src="docs/screenshots/13-backup.png" alt="영구 저장과 백업" width="512">

### 14. 실패 시 데이터 보존

아래는 초기 5개 테스트의 실행 화면입니다. 현재 [테스트 코드](test_budget.py)는 재실행, 부분 등록, 파일 교체 실패, 종료 코드, 다단계 병합 등을 포함해 14개를 검사합니다.

<img src="docs/screenshots/14-tests.png" alt="실패 시 데이터 보존" width="699">

### 15. 제너레이터와 원자적 저장

거래를 한 행씩 읽고 변경 시 임시 파일을 디스크에 기록한 뒤 원본과 교체합니다.

**제너레이터가 검증한 거래를 한 건씩 전달하는 코드**

<img src="docs/screenshots/15-stream1.png" alt="제너레이터가 검증한 거래를 한 건씩 전달하는 코드" width="788">

**임시 파일을 디스크에 기록하고 원본을 교체하는 코드**

<img src="docs/screenshots/15-stream2.png" alt="임시 파일을 디스크에 기록하고 원본을 교체하는 코드" width="698">

### 16. 타입 힌트와 예외 처리 데코레이터

거래 필드의 타입을 선언하고 공통 오류 처리를 진입점에 적용합니다.

**Transaction 데이터 클래스의 필드별 타입 힌트**

<img src="docs/screenshots/16-design1.png" alt="Transaction 데이터 클래스의 필드별 타입 힌트" width="407">

**오류 메시지와 종료 코드를 처리하는 handle_errors 정의**

<img src="docs/screenshots/16-design2.png" alt="오류 메시지와 종료 코드를 처리하는 handle_errors 정의" width="790">

**main 함수에 적용한 예외 처리 데코레이터**

<img src="docs/screenshots/16-design3.png" alt="main 함수에 적용한 예외 처리 데코레이터" width="414">
