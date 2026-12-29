import argparse
import csv
import sys
import unicodedata
from functools import wraps
from itertools import chain, islice
from pathlib import Path
from typing import Callable, Iterable

from .models import Transaction, ValidationError, positive, month, day
from .service import Ledger, FIELDS
from .storage import Repository, locked


def error_hint(exc: Exception) -> str:
    if isinstance(exc, FileExistsError):
        return "기존 파일은 보호됩니다. 새 파일명을 지정하세요"
    if isinstance(exc, FileNotFoundError):
        return "입력 파일과 출력 폴더의 경로를 확인하세요. 공백이 있으면 따옴표로 감싸세요"
    if isinstance(exc, PermissionError):
        return "저장 폴더의 읽기·쓰기 권한과 파일 잠금 상태를 확인하세요"
    if isinstance(exc, UnicodeDecodeError):
        return "파일을 UTF-8로 저장한 뒤 다시 시도하세요"
    if isinstance(exc, csv.Error):
        return "CSV 따옴표와 줄바꿈을 확인하세요. 전체 가져오기를 취소했습니다"
    if isinstance(exc, OSError):
        return "저장 공간과 폴더 권한을 확인하고 재시도 전에 list로 저장 결과를 확인하세요"
    if isinstance(exc, ValidationError):
        return exc.hint
    return "입력값과 파일 형식을 확인하세요. 명령별 -help를 참고하세요"


def show_error(exc: Exception) -> None:
    print(f"[오류] {exc}\n[힌트] {error_hint(exc)}", file=sys.stderr)


def report_row(number: int, reason: str) -> None:
    print(f"[오류] CSV {number}행: {reason}", file=sys.stderr)


def handle_errors(func: Callable[[], None]) -> Callable[[], int]:
    @wraps(func)
    def run() -> int:
        try:
            func()
            return 0
        except (EOFError, KeyboardInterrupt):
            print("\n[오류] 입력 중단\n[힌트] 명령을 다시 실행하세요", file=sys.stderr)
            return 130
        except Exception as exc:
            show_error(exc)
            return 1
    return run


class Parser(argparse.ArgumentParser):
    def __init__(self, **kwargs):
        super().__init__(add_help=False, allow_abbrev=False, **kwargs)
        self.add_argument("-h", "-help", "--help", action="help", help="사용법")
        self.option("data-dir", default=argparse.SUPPRESS, help="저장 폴더 (기본 ./data)")

    def option(self, key: str, **kwargs) -> None:
        self.add_argument("-" + key, "--" + key, **kwargs)

    def error(self, message: str) -> None:
        self.exit(2, f"[오류] {message}\n[힌트] {self.prog} -help 로 사용법을 확인하세요\n")


def parser() -> Parser:
    root = Parser(prog="python3 -m budget_app", description="콘솔 가계부")
    commands = root.add_subparsers(dest="cmd")
    commands.add_parser("add", help="대화형 거래 추가")
    commands.add_parser("backup", help="ZIP 백업")
    commands.add_parser("list", help="최근 거래").option("limit", default="20", help="기본 20건")
    for name in ("update", "delete"):
        p = commands.add_parser(name, help="거래 수정" if name == "update" else "거래 삭제")
        p.option("id", required=True)
        if name == "update":
            for key in FIELDS:
                p.option(key)
    for name in ("search", "export"):
        p = commands.add_parser(name, help="조건 검색" if name == "search" else "CSV 내보내기")
        p.option("from", dest="start", metavar="YYYY-MM-DD")
        p.option("to", dest="end", metavar="YYYY-MM-DD")
        if name == "export":
            p.description = "-month 또는 -from과 -to를 함께 지정하세요"
            p.option("out", required=True)
            p.option("month")
        else:
            p.option("type", choices=["income", "expense"])
            for key in ("category", "q", "tag"):
                p.option(key)
    p = commands.add_parser("import", help="CSV 가져오기")
    p.option("from", dest="source", required=True)
    p.option("partial", action="store_true",
             help="검증을 통과한 행만 저장 (기본은 오류 발생 시 전체 취소)")
    p = commands.add_parser("summary", help="월별 요약")
    p.option("month", required=True, metavar="YYYY-MM")
    p.option("top", default="5", help="기본 5개")
    for name, actions, description in [
        ("category", ("add", "list", "remove"), "카테고리 관리"),
        ("budget", ("set", "get"), "월 예산 관리"),
        ("repeat", ("add", "list", "run", "remove"), "월 반복 거래")]:
        subs = commands.add_parser(name, help=description).add_subparsers(dest="action", required=True)
        for action in actions:
            p = subs.add_parser(action)
            if name == "category" and action != "list":
                p.option("name", help="생략하면 대화형 입력")
            if name == "budget" or action == "run":
                p.option("month", required=True, metavar="YYYY-MM")
            if action == "set":
                p.option("amount", required=True)
            if name == "repeat" and action == "remove":
                p.option("id", required=True)
    return root


def table(rows: Iterable[Transaction]) -> None:
    def line(values: Iterable[str]) -> str:
        cells = []
        for value, width in zip(values, (35, 10, 7, 12, 10, 16, 8)):
            value = "".join(c if c.isprintable() else " " for c in value)
            size = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in value)
            cells.append(value + " " * max(0, width - size))
        return " | ".join(cells).rstrip()

    count = 0
    for count, tx in enumerate(rows, 1):
        if count == 1:
            print(line(("ID", "날짜", "타입", "카테고리", "금액", "메모", "태그")))
        print(line(str(getattr(tx, k)) for k in ("id", *FIELDS)))
    if not count:
        print("데이터 없음")


def prompt(ledger: Ledger) -> Transaction:
    print("등록 카테고리", ", ".join(sorted(ledger.repo.categories)))
    labels = ("날짜(YYYY-MM-DD)", "타입(income/expense)", "카테고리", "금액(양수 정수)",
              "메모(선택)", "태그(쉼표 구분, 선택)")
    fields = {}
    for key, label in zip(FIELDS, labels):
        value = input(label + ": ").strip()
        if key == "date":
            day(value)
        elif key == "amount":
            positive(value)
        elif key == "type" and value not in ("income", "expense"):
            raise ValidationError("잘못된 거래 타입입니다", "수입은 income, 지출은 expense를 사용하세요")
        elif key == "category" and value not in ledger.repo.categories:
            raise ValidationError("미등록 카테고리입니다", "category add로 먼저 등록하세요")
        fields[key] = value
    return ledger.make(fields)


def execute(a: argparse.Namespace, ledger: Ledger) -> None:
    repo = ledger.repo
    cmd = a.cmd
    if cmd == "add":
        tx = prompt(ledger)
        ledger.insert([tx])
        print(f"[저장 완료] id={tx.id}")
    elif cmd == "list":
        table(islice(repo.records(), positive(a.limit)))
    elif cmd == "search":
        table(ledger.search(a.start or "", a.end or "", category=a.category or "",
                            kind=a.type or "", q=a.q or "", tag=a.tag or ""))
    elif cmd in ("update", "delete"):
        changes = {k: vars(a)[k] for k in FIELDS if vars(a).get(k) is not None}
        ledger.change(a.id, changes if cmd == "update" else None)
        print(f"[{'수정' if cmd == 'update' else '삭제'} 완료] id={a.id}")
    elif cmd == "category":
        if a.action == "list":
            for name in sorted(repo.categories):
                print("-", name)
        else:
            name = (a.name if a.name is not None else input("카테고리명: ")).strip()
            ledger.category(a.action, name)
            print(f"[완료] {a.action} category={name}")
    elif cmd == "budget":
        if a.action == "set":
            ledger.budget(a.month, a.amount)
            print("[저장 완료]", a.month, "예산", a.amount, "원")
        else:
            limit = repo.budgets.get(month(a.month))
            print(a.month, f"예산 {limit}원" if limit else "예산 미설정")
    elif cmd == "summary":
        for line in ledger.summary(a.month, positive(a.top)):
            print(line)
    elif cmd == "export":
        count = ledger.export(Path(a.out), a.month or "", a.start or "", a.end or "")
        print(f"[완료] {a.out} ({count}건)")
    elif cmd == "import":
        result = ledger.load(Path(a.source), partial=a.partial, on_error=report_row)
        if result.failed and not result.imported:
            raise ValidationError(
                f"CSV 등록 취소: imported=0, valid={result.valid}, failed={result.failed}",
                "저장된 행이 없습니다. 표시된 오류 행을 수정하고 다시 가져오세요",
            )
        if result.failed:
            print(f"[부분 완료] imported={result.imported}, skipped={result.failed}")
            print("[힌트] 정상 행은 이미 저장했습니다. 실패한 행만 수정해 별도 CSV로 가져오세요",
                  file=sys.stderr)
            raise SystemExit(3)
        print(f"[완료] imported={result.imported}, skipped=0")
    elif cmd == "backup":
        print("[백업 완료]", repo.backup())
    elif cmd == "repeat":
        if a.action == "add":
            print("첫 적용일을 입력하세요. 매월 같은 날에 적용됩니다.")
            tx = prompt(ledger)
            repo.write(chain([tx], repo.records("rules")), "rules")
            print(f"[규칙 저장 완료] id={tx.id}")
        elif a.action == "list":
            table(repo.records("rules"))
        elif a.action == "run":
            print(f"[완료] {ledger.repeat(a.month)}건 생성")
        else:
            if not any(t.id == a.id for t in repo.records("rules")):
                raise ValueError("없는 규칙입니다. repeat list를 확인하세요")
            repo.write((t for t in repo.records("rules") if t.id != a.id), "rules")
            print("[규칙 삭제 완료]", a.id)


def run_command(args: argparse.Namespace, root: Path) -> None:
    with locked(root):
        execute(args, Ledger(Repository(root)))


def menu_args(choice: str) -> list[str]:
    commands = ["add", "list", "search", "update", "delete", "summary",
                "budget", "category", "import", "export", "repeat", "backup"]
    if choice not in map(str, range(1, len(commands) + 1)):
        raise ValueError("0부터 12 사이의 번호를 선택하세요")
    cmd = commands[int(choice) - 1]
    args = [cmd]

    def ask(key: str, label: str, optional: bool = False) -> None:
        value = input(label + (" (선택)" if optional else "") + ": ").strip()
        if value:
            args.append(f"--{key}={value}")
        elif not optional:
            raise ValueError(f"{label} 값을 입력하세요")

    def period() -> None:
        ask("month", "월 YYYY-MM")

    if cmd == "list":
        ask("limit", "조회 건수, 기본 20", True)
    elif cmd == "search":
        for key, label in [("from", "시작일"), ("to", "종료일"), ("category", "카테고리"),
                           ("type", "income/expense"), ("q", "메모 키워드"), ("tag", "태그")]:
            ask(key, label, True)
    elif cmd in ("update", "delete"):
        ask("id", "거래 ID")
        if cmd == "update":
            print("엔터를 누르면 기존 값을 유지합니다.")
            for key, label in zip(FIELDS, ["날짜", "income/expense", "카테고리", "금액", "메모", "태그"]):
                ask(key, label, True)
    elif cmd == "summary":
        period()
        ask("top", "상위 개수, 기본 5", True)
    elif cmd in ("budget", "category", "repeat"):
        actions = {"budget": ("set", "get"), "category": ("add", "list", "remove"),
                   "repeat": ("add", "list", "remove", "run")}[cmd]
        labels = {"set": "설정", "get": "조회", "add": "추가", "list": "목록",
                  "remove": "삭제", "run": "월별 생성"}
        options = {str(i): action for i, action in enumerate(actions, 1)}
        print("   ".join(f"{i}. {labels[action]}" for i, action in options.items()))
        action = options.get(input("번호 > ").strip())
        if not action:
            raise ValueError("표시된 번호를 선택하세요")
        args.append(action)
        if action in ("set", "get", "run"):
            period()
        if action == "set":
            ask("amount", "예산 금액")
        if cmd == "repeat" and action == "remove":
            ask("id", "규칙 ID")
    elif cmd == "import":
        ask("from", "가져올 CSV 경로")
        if input("오류 행을 제외하고 정상 행만 저장할까요? [y/N] ").strip().lower() in ("y", "yes"):
            args.append("-partial")
    elif cmd == "export":
        ask("out", "새 CSV 경로")
        ask("month", "월 YYYY-MM, 기간 지정은 엔터", True)
        if len(args) == 2:
            ask("from", "시작일")
            ask("to", "종료일")
    return args


def menu(root: Path, cli: Parser) -> None:
    while True:
        print("""
========== 나의 가계부 ==========
 1. 거래 추가       2. 거래 목록
 3. 거래 검색       4. 거래 수정
 5. 거래 삭제       6. 월별 요약
 7. 예산 관리       8. 카테고리 관리
 9. CSV 가져오기   10. CSV 내보내기
11. 반복 내역 관리  12. 백업
 0. 종료
=================================""")
        try:
            choice = input("메뉴를 선택하세요 > ").strip()
            if choice == "0":
                return
            args = cli.parse_args(menu_args(choice))
            run_command(args, root)
        except (EOFError, KeyboardInterrupt):
            print("\n가계부를 종료합니다.")
            return
        except SystemExit:
            continue
        except Exception as exc:
            show_error(exc)


@handle_errors
def main() -> None:
    cli = parser()
    args = cli.parse_args()
    root = Path(getattr(args, "data_dir", "./data"))
    if args.cmd is None:
        menu(root, cli)
    else:
        run_command(args, root)
