import csv
from calendar import monthrange
from collections import Counter
from dataclasses import asdict, dataclass, replace
from heapq import merge
from itertools import chain, islice
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable, Iterable, Iterator

from .models import Transaction, ValidationError, new_id, positive, day, month
from .storage import Repository, atomic

FIELDS = ("date", "type", "category", "amount", "memo", "tags")


@dataclass
class ImportResult:
    valid: int = 0
    failed: int = 0
    imported: int = 0


class Ledger:
    def __init__(self, repo: Repository):
        self.repo = repo

    def make(self, fields: dict[str, str], old: Transaction | None = None) -> Transaction:
        data = asdict(old) if old else {"id": new_id()}
        data.update(fields)
        data["amount"] = positive(data["amount"])
        data["tags"] = ",".join(t.strip() for t in data.get("tags", "").split(",") if t.strip())
        tx = Transaction(**data)
        tx.validate(self.repo.categories)
        return tx

    def insert(self, sorted_rows: Iterable[Transaction]) -> None:
        self.repo.write(merge(sorted_rows, self.repo.records(), key=Transaction.order))

    def change(self, identifier: str, fields: dict[str, str] | None) -> None:
        old = next((t for t in self.repo.records() if t.id == identifier), None)
        if old is None:
            raise ValidationError("없는 데이터입니다", "같은 장부의 list에서 TX-로 시작하는 전체 ID를 복사하세요")
        rest = (t for t in self.repo.records() if t.id != identifier)
        if fields is None:
            self.repo.write(rest)
        else:
            if not fields:
                raise ValueError("수정할 옵션을 지정하세요 (예: -amount 1000)")
            self.repo.write(merge([self.make(fields, old)], rest, key=Transaction.order))

    def category(self, action: str, name: str) -> None:
        cats = self.repo.categories
        if not name or not name.isprintable():
            raise ValueError("카테고리명을 입력하세요")
        if action == "add":
            if name in cats:
                raise ValueError("이미 등록된 카테고리입니다")
            cats.add(name)
        else:
            if name not in cats:
                raise ValueError("미등록 카테고리입니다")
            if len(cats) == 1:
                raise ValueError("카테고리를 하나 이상 남겨 주세요")
            if any(t.category == name for t in chain(self.repo.records(), self.repo.records("rules"))):
                raise ValidationError(
                    "거래 또는 반복 규칙에서 사용 중인 카테고리입니다",
                    "search -category 이름 및 repeat list로 참조 내역을 확인하세요",
                )
            cats.remove(name)
        self.repo.save_categories()

    def search(self, start: str = "", end: str = "", period: str = "",
               category: str = "", kind: str = "", q: str = "", tag: str = "") -> Iterator[Transaction]:
        if start:
            day(start)
        if end and day(end) < start:
            raise ValueError("시작일은 종료일 이하여야 합니다")
        if period:
            month(period)
        if category and category not in self.repo.categories:
            raise ValueError("category list에서 등록된 카테고리를 확인하세요")
        for t in self.repo.records():
            if start and t.date < start:
                break
            if end and t.date > end or not t.date.startswith(period):
                continue
            if category and category != t.category or kind and kind != t.type:
                continue
            if tag and tag not in t.tags.split(","):
                continue
            if q.casefold() in t.memo.casefold():
                yield t

    def budget(self, period: str, amount: str) -> None:
        self.repo.budgets[month(period)] = positive(amount)
        self.repo.save("budgets", ({"month": m, "amount": n}
                                   for m, n in sorted(self.repo.budgets.items())))

    def summary(self, period: str, top: int) -> Iterator[str]:
        income = 0
        costs: Counter[str] = Counter()
        for t in self.search(period=month(period)):
            if t.type == "income":
                income += t.amount
            else:
                costs[t.category] += t.amount
        spent = costs.total()
        if not income and not spent:
            yield "데이터 없음"
        yield f"총 수입 {income}원 | 총 지출 {spent}원 | 잔액 {income-spent}원"
        if limit := self.repo.budgets.get(period):
            tenths = (spent * 1000 + limit // 2) // limit
            yield f"예산 {limit}원 (사용률 {tenths//10}.{tenths%10}%)"
            if spent > limit:
                yield f"[경고] 예산 초과 {spent-limit}원"
        yield f"지출 TOP {top}"
        for rank, (name, amount) in enumerate(costs.most_common(top), 1):
            yield f"{rank}) {name} {amount}원"

    def repeat(self, period: str) -> int:
        last = monthrange(*map(int, month(period).split("-")))[1]
        pending = {}
        for rule in self.repo.records("rules"):
            if rule.date[:7] <= period:
                key = rule.id + "/" + period
                when = f"{period}-{min(last, int(rule.date[-2:])):02d}"
                pending[key] = replace(rule, date=when, occurrence=key, id=new_id())
        for t in self.repo.records():
            pending.pop(t.occurrence, None)
        if pending:
            self.insert(sorted(pending.values(), key=Transaction.order))
        return len(pending)

    def export(self, path: Path, period: str, start: str, end: str) -> int:
        if not (period and not (start or end) or not period and start and end):
            raise ValueError("-month 또는 -from과 -to 한 쌍을 지정하세요")
        count = 0
        with atomic(path, exclusive=True) as file:
            writer = csv.DictWriter(file, FIELDS, extrasaction="ignore")
            writer.writeheader()
            for t in self.search(start, end, period):
                writer.writerow(asdict(t))
                count += 1
        return count

    def csv_rows(self, path: Path, result: ImportResult,
                 on_error: Callable[[int, str], None]) -> Iterator[Transaction]:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, strict=True)
            names = reader.fieldnames or []
            if not set(FIELDS[:4]) <= set(names) <= set(FIELDS) or len(set(names)) != len(names):
                raise ValidationError("CSV 헤더가 올바르지 않습니다", f"첫 줄 예시: {','.join(FIELDS)}")
            # 파싱 오류는 행 경계를 신뢰할 수 없어 부분 모드에서도 중단한다.
            for row in reader:
                try:
                    if None in row or None in row.values():
                        raise ValueError("열 개수가 헤더와 다릅니다")
                    tx = self.make(row)
                except ValueError as exc:
                    result.failed += 1
                    detail = f"{exc} ({exc.hint})" if isinstance(exc, ValidationError) else str(exc)
                    on_error(reader.line_num, detail)
                    continue
                result.valid += 1
                yield tx

    def load(self, path: Path, *, partial: bool,
             on_error: Callable[[int, str], None]) -> ImportResult:
        result = ImportResult()
        with TemporaryDirectory(dir=self.repo.root) as folder:
            tmp = Repository(Path(folder))
            tmp.categories = self.repo.categories
            rows = self.csv_rows(path, result, on_error)
            runs: list[str] = []
            while batch := list(islice(rows, 1000)):
                name = str(len(runs))
                tmp.write(sorted(reversed(batch), key=Transaction.order), name)
                runs.append(name)
            if result.failed and not partial:
                return result

            # 같은 날짜면 CSV에서 뒤에 입력된 거래를 먼저 보여 준다.
            runs.reverse()
            # 한 번에 최대 16개 파일을 열어 중간 파일 재작성 횟수를 줄인다.
            fan_in = 16
            while len(runs) > fan_in:
                next_runs = []
                for i in range(0, len(runs), fan_in):
                    group = runs[i:i+fan_in]
                    name = group[0] + "m"
                    streams = (tmp.records(p) for p in group)
                    tmp.write(merge(*streams, key=Transaction.order), name)
                    for p in group:
                        tmp.path(p).unlink()
                    next_runs.append(name)
                runs = next_runs
            if runs:
                streams = (tmp.records(p) for p in runs)
                self.insert(merge(*streams, key=Transaction.order))
                result.imported = result.valid
        return result
