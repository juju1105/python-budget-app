import csv
from calendar import monthrange
from collections import Counter
from dataclasses import asdict, replace
from heapq import merge
from itertools import chain, islice
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterable, Iterator

from .models import Transaction, new_id, positive, day, month
from .storage import Repository, atomic

FIELDS = ("date", "type", "category", "amount", "memo", "tags")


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
            raise ValueError("없는 데이터입니다. list에서 id를 확인하세요")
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
                raise ValueError("거래 또는 반복 규칙에서 사용 중인 카테고리입니다")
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

    def csv_rows(self, path: Path) -> Iterator[Transaction]:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, strict=True)
            names = reader.fieldnames or []
            if not set(FIELDS[:4]) <= set(names) <= set(FIELDS) or len(set(names)) != len(names):
                raise ValueError(f"CSV 헤더를 확인하세요: {','.join(FIELDS)}")
            for row in reader:
                try:
                    if None in row or None in row.values():
                        raise ValueError("열 개수가 헤더와 다릅니다")
                    yield self.make(row)
                except ValueError as exc:
                    raise ValueError(f"CSV {reader.line_num}행: {exc}") from exc

    def load(self, path: Path) -> int:
        # 정렬된 작은 파일들을 두 개씩 병합해 메모리와 열린 파일 수를 제한한다.
        count = 0
        with TemporaryDirectory(dir=self.repo.root) as folder:
            tmp = Repository(Path(folder))
            tmp.categories = self.repo.categories
            rows = self.csv_rows(path)
            runs: list[str] = []
            while batch := list(islice(rows, 1000)):
                count += len(batch)
                name = str(count)
                tmp.write(sorted(reversed(batch), key=Transaction.order), name)
                runs.append(name)
            runs.reverse()
            while len(runs) > 1:
                paired = []
                for i in range(0, len(runs), 2):
                    pair = runs[i:i+2]
                    name = pair[0] + "m"
                    tmp.write(merge(*(tmp.records(p) for p in pair), key=Transaction.order), name)
                    for p in pair:
                        tmp.path(p).unlink()
                    paired.append(name)
                runs = paired
            if runs:
                self.insert(tmp.records(runs[0]))
        return count
