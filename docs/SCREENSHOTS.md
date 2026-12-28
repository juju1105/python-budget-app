# 가계부 실행 화면 촬영 가이드

[README로 돌아가기](../README.md)

## 촬영 준비

Mac 터미널에서 README가 있는 폴더로 이동한 뒤 아래 코드를 한 번 실행하세요. 새 임시 장부를 사용하므로 기존 data 폴더에 영향을 주지 않습니다. b는 이 터미널에서만 사용하는 실행 단축 함수입니다.

```sh
D=$(mktemp -d ./demo-XXXXXX)
b() { python3 -m budget_app -data-dir "$D" "$@"; }
echo "$D"
```

같은 터미널에서 01부터 순서대로 진행하세요. 처음부터 다시 찍을 때는 준비 코드를 다시 실행하세요. 03, 12는 입력을 기다리므로 명령을 한 줄씩 실행하세요. 09에서 설정한 TX는 11까지 유지하세요.

- 터미널 폭은 125자 이상으로 늘리고 각 장면 전에 Control+L로 화면을 정리하세요.
- Shift+Command+4로 명령과 결과만 캡처하세요. 사용자 이름, 실제 거래, 개인 경로는 잘라내세요.
- 아래 파일명 그대로 PNG를 docs/screenshots/에 저장하세요. 확장자가 중복되지 않게 확인하세요.
- 각 사진을 저장한 뒤 README의 해당 이미지 줄 양쪽에서 `<!--`와 `-->`만 제거하세요. 아직 찍지 않은 사진은 주석으로 두면 GitHub에 깨진 이미지가 보이지 않습니다.


## 01. 메인 메뉴와 도움말

저장 파일 `01-menu.png`

```sh
b search -help
b
```

검색 옵션과 번호 메뉴가 보이게 찍고 0으로 종료하세요.

## 02. 카테고리 등록

저장 파일 `02-category.png`

```sh
b category add -name cafe
b category list
```

추가 완료 문구와 목록의 cafe를 함께 담으세요.

## 03. 대화형 거래 추가

저장 파일 `03-add.png`

```sh
b add
```

순서대로 2024-01-15, expense, cafe, 15000, 점심, meal,work를 입력하세요. 마지막 두 태그는 한 줄에 meal,work로 입력합니다. 입력 내용과 저장 ID를 찍으세요.

## 04. CSV 일괄 등록

저장 파일 `04-import.png`

```sh
printf '%s\n' 'date,type,category,amount,memo,tags' '2024-01-20,income,salary,3000000,월급,pay' '2024-01-10,expense,transport,20000,버스,ride' > "$D/in.csv"
cat "$D/in.csv"
b import -from "$D/in.csv"
```

CSV 원문과 imported=2, skipped=0을 담으세요.

## 05. 최신순 목록과 출력 정렬

저장 파일 `05-list.png`

```sh
b list
b list -limit 2
```

전체 3건의 날짜가 20일, 15일, 10일 순이고 두 번째 표에는 2건만 보이게 찍으세요.

## 06. 조건 검색

저장 파일 `06-search.png`

```sh
b search -from 2024-01-01 -to 2024-01-31 -category cafe -type expense -q 점심 -tag meal
```

검색 명령 전체와 cafe 한 건을 찍으세요. ID를 복사해 다음 단계에서 사용합니다.

## 07. 월 예산과 지출 순위

저장 파일 `07-budget.png`

```sh
b budget set -month 2024-01 -amount 30000
b budget get -month 2024-01
b summary -month 2024-01 -top 2
b summary -month 2024-02
```

수입 3000000원, 지출 35000원, 잔액 2965000원, 116.7%, 초과 5000원, 지출 순위와 2월 데이터 없음을 담으세요.

## 08. CSV 내보내기

저장 파일 `08-export.png`

```sh
b export -out "$D/out.csv" -month 2024-01
cat "$D/out.csv"
b export -out "$D/week.csv" -from 2024-01-14 -to 2024-01-16
```

월 3건, 기간 1건과 CSV 헤더, 큰따옴표 안의 태그를 찍으세요.

## 09. 거래 수정

저장 파일 `09-update.png`

```sh
TX='TX-실제ID'
b update -id "$TX" -amount 13000 -memo 저녁
b search -category cafe
```

첫 줄의 TX-실제ID 전체를 06번에서 복사한 ID로 교체하세요. 같은 ID의 금액과 메모가 13000, 저녁으로 바뀐 화면을 찍으세요.

## 10. 입력 검증과 오류 종료

저장 파일 `10-errors.png`

```sh
b update -id "$TX" -date 2024-02-30
echo $?
b update -id "$TX" -amount 0
b search -category cafe
```

오류와 힌트, 종료 코드 1, 기존 13000원 거래를 함께 담으세요.

## 11. 삭제와 참조 보호

저장 파일 `11-delete.png`

```sh
b category remove -name cafe
b delete -id "$TX"
b delete -id "$TX"
b category remove -name cafe
b category list
```

사용 중 오류, 삭제 성공, 없는 데이터, 카테고리 삭제 결과를 순서대로 찍으세요.

## 12. 반복 내역 생성

저장 파일 `12-repeat.png`

```sh
b repeat add
b repeat list
b repeat run -month 2024-02
b repeat run -month 2024-02
b search -from 2024-02-01
```

첫 명령만 먼저 실행하고 2024-01-31, expense, rent, 500000, 월세, home을 한 줄씩 입력하세요. 나머지를 실행해 1건 생성, 0건 생성과 2월 29일을 찍으세요.

## 13. 영구 저장과 백업

저장 파일 `13-backup.png`

```sh
b backup
ls -1 "$D"/*.jsonl
unzip -l "$D"/backup-*.zip
```

시각이 포함된 ZIP 이름과 내부 JSONL 4개를 찍으세요.

## 14. 실패 시 데이터 보존

저장 파일 `14-tests.png`

```sh
python3 -m unittest -v
```

테스트 이름 5개와 OK를 담으세요. 실패 시 보존 검증은 test_safe_failure와 test_csv에 있습니다.

## 15. 제너레이터와 원자적 저장

저장 파일 `15-stream.png`

```sh
grep -A 14 'def records' budget_app/storage.py
grep -A 16 'def atomic' budget_app/storage.py
```

yield tx, fsync, os.replace가 보이게 찍으세요. 코드 구조의 근거이며 메모리 사용량 측정 결과는 아닙니다.

## 16. 타입 힌트와 예외 처리 데코레이터

저장 파일 `16-design.png`

```sh
grep -A 9 '@dataclass' budget_app/models.py
grep -A 16 'def handle_errors' budget_app/cli.py
grep -A 2 '@handle_errors' budget_app/cli.py
```

Transaction 필드, 데코레이터 정의와 main 적용 부분을 담으세요.

## GitHub에 올리기 전 확인

미션에는 Git 제출 방식이 지정되어 있지 않습니다. 아래는 새 빈 GitHub 저장소에 올릴 때 사용할 수 있는 예시입니다. 별도 수업 지침이 있으면 그 지침을 따르세요.

README 미리보기에서 이미지가 보이는지 확인하세요. 처음이라면 프로젝트 루트에서 다음을 실행하세요.

```sh
git init -b main
git add .gitignore README.md budget_app/*.py test_budget.py docs/
git diff --cached --name-only
```

실제 장부, 백업, 개인 정보가 포함되지 않았는지 목록과 사진을 확인한 뒤 아래 주소를 본인 저장소 주소로 교체하세요.

```sh
git commit -m "콘솔 가계부 구현 및 기능별 실행 화면 추가"
git remote add origin https://github.com/USERNAME/REPOSITORY.git
git push -u origin main
```

기존 저장소라면 초기화와 원격 주소 추가를 생략하고 현재 브랜치와 원격 주소를 확인하세요. 업로드 후 GitHub에서 README 이미지와 가이드 링크를 다시 확인하세요.
