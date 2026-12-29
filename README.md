# 콘솔 가계부

수입과 지출을 기록하고 월별 예산을 관리하는 파일 기반 Python CLI입니다. [기능별 실행 예시](#기능별-실행-예시)를 참고하세요.

Python 3.10 이상과 표준 라이브러리만 사용합니다. 압축을 풀고 이 README가 있는 폴더에서 터미널을 여세요. 환경에 따라 `python3` 대신 `python`을 사용하세요.

[과제 목표와 구현 원리](#과제-목표와-구현-원리)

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

가져올 때 선택 열은 헤더에서 생략하거나 값을 비워 두세요. 추가 열과 중복 열은 허용하지 않습니다. 오류가 하나라도 있으면 전체 등록을 취소합니다. **가져올 때마다 새 ID를 발급하므로 같은 파일을 다시 가져오면 거래가 중복됩니다.** 사용자 정의 카테고리는 먼저 등록하세요.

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

## 저장 방식과 구조

첫 실행에 UTF-8 JSONL 파일을 자동 생성합니다. 각 줄은 JSON 객체 하나입니다.

| 파일 | 내용 |
|---|---|
| transactions.jsonl | id, date, type, category, amount, memo, tags, occurrence(반복 생성 키) |
| categories.jsonl | name. 비어 있으면 food, transport, rent, salary, etc 생성 |
| budgets.jsonl | month, amount |
| rules.jsonl | 거래와 같은 구조의 반복 규칙. date는 첫 적용일 |

- `models.py`의 불변 dataclass Transaction과 타입 힌트가 거래 구조를 정의합니다. 입력 검증은 실행 시 수행합니다.
- `storage.py`의 Repository.records는 Iterator[Transaction]을 반환합니다. yield로 한 건씩 전달하므로 목록은 필요한 건수에서 읽기를 멈춥니다. 카테고리와 월 예산은 메모리에 둡니다.
- `service.py`는 날짜 내림차순을 유지하며 새 거래를 병합합니다. 같은 날짜에서는 새로 추가하거나 수정한 거래가 앞에 옵니다. 쓰기에는 기존 거래 수에 비례한 시간이 듭니다. CSV는 1,000행씩 임시 파일에 정렬한 뒤 두 파일씩 병합하므로 여유 디스크 공간이 필요합니다.
- 저장 폴더의 .lock으로 동시 실행을 직렬화합니다. 입력 대기 중에는 다른 명령도 기다립니다. JSONL 변경은 같은 폴더에 임시 파일을 쓴 후 fsync와 os.replace로 교체합니다. 직접 파일을 편집하면 날짜 순서와 참조 관계가 깨질 수 있습니다.
- `cli.py`는 명령 해석, 입력과 표 출력을 담당합니다. handle_errors 데코레이터가 예외를 오류 메시지와 종료 코드로 변환합니다.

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

| 계층 | 거래 추가에서 맡은 일 | 변경 예시 |
|---|---|---|
| [CLI](budget_app/cli.py) | `prompt`가 값을 묻고 `execute`가 저장 결과를 출력합니다. | 입력 안내 문구 변경 |
| [서비스](budget_app/service.py) | `Ledger.make`가 입력을 거래로 만들고 `insert`가 저장 순서를 정합니다. | 같은 날짜의 거래 순서 변경 |
| [모델](budget_app/models.py) | `Transaction`이 필드를 정의하고 `validate`가 날짜, 양수 금액, 타입, 카테고리를 검사합니다. | 거래에 필요한 필드 변경 |
| [저장소](budget_app/storage.py) | `Repository`가 JSONL을 읽고 임시 파일을 원본과 교체합니다. | 파일 기록 방식 변경 |

예를 들어 목록의 열 너비는 CLI에서 조정합니다. 이때 예산 계산식이나 파일 저장 코드는 그대로 유지할 수 있습니다.

### 3. 10만 건에서 최근 3건만 읽는 방법

[저장소의 records](budget_app/storage.py)는 각 행을 거래로 변환하고 검증한 뒤 `yield tx`에서 한 건을 전달하고 멈춥니다. 호출자가 다음 건을 요청하면 멈춘 위치에서 이어서 실행합니다. 목록에서는 다음 코드로 요청 수를 제한합니다.

```python
table(islice(repo.records(), positive(a.limit)))
```

파일에 최신 날짜가 먼저 오므로 `list -limit 3`은 최대 세 거래만 변환합니다. 반면 월별 요약은 파일 끝까지 읽을 수 있습니다. 이때도 거래 전체를 목록으로 모으지 않고 수입 합계와 카테고리별 지출 합계만 유지합니다. 날짜 순서를 유지하는 대가로 거래 추가·수정·삭제 시 파일 전체를 다시 씁니다.

### 4. 예외 처리 데코레이터를 둔 이유

[CLI](budget_app/cli.py)의 실행 진입점에서 공통 오류 처리를 적용합니다.

```python
@handle_errors
def main() -> None:
    # 명령 해석과 실행
    ...
```

`@handle_errors`는 `main = handle_errors(main)`과 같은 의미입니다. 단일 명령에서 금액 0을 입력하면 검증 함수가 오류를 발생시키고, 감싸고 있는 함수가 원인과 힌트를 출력한 뒤 1을 반환합니다. 성공하면 0을 반환합니다. [진입 모듈](budget_app/__main__.py)의 `raise SystemExit(main())`이 이 값을 종료 코드로 전달합니다.

이렇게 하면 각 거래 처리 함수에 오류 출력 코드를 반복할 필요가 없습니다. 번호 메뉴에서는 실패해도 다음 선택을 받을 수 있도록 메뉴 반복문이 오류를 따로 처리합니다. 이 프로젝트에서 데코레이터로 분리한 기능은 예외 처리입니다.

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

## 테스트

`python3 -m unittest -v`로 임시 장부에서 CRUD, 검색, 예산, CSV 병합과 실패 시 원본 보존, 반복 생성, 백업을 검사합니다.

## 기능별 실행 예시

아래 화면은 별도 시연 장부에서 실행한 결과입니다. 화면의 `b`는 `python3 -m budget_app -data-dir "$D"`를 실행하는 셸 함수입니다. `$D`는 시연 장부 폴더, `$TX`는 수정·삭제할 거래 ID입니다.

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

자동 테스트는 파일 교체 실패와 잘못된 CSV 입력 후 기존 데이터가 유지되는지 검사합니다.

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
