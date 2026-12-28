import json
import os
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Iterable, Iterator, TextIO
from zipfile import ZipFile, ZIP_DEFLATED

from .models import Transaction, month, positive


@contextmanager
def atomic(path: Path, *, exclusive: bool = False) -> Iterator[TextIO]:
    with NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent,
                            delete=False) as file:
        temp = Path(file.name)
        try:
            yield file
            file.flush()
            os.fsync(file.fileno())
            file.close()
            if exclusive:
                os.link(temp, path)
            else:
                os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


@contextmanager
def locked(root: Path) -> Iterator[None]:
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


class Repository:
    names = ("categories", "transactions", "budgets", "rules")

    def __init__(self, root: Path):
        self.root = root
        for name in self.names:
            path = self.path(name)
            if path.is_symlink():
                raise ValueError(f"저장 파일의 심볼릭 링크를 확인하세요: {path}")
            if not path.exists():
                path.touch()
        self.categories = {r["name"] for r in self.rows("categories")}
        if not self.categories:
            self.categories = {"food", "transport", "rent", "salary", "etc"}
            self.save_categories()
        self.budgets = {month(r["month"]): positive(r["amount"])
                        for r in self.rows("budgets")}

    def path(self, name: str) -> Path:
        return self.root / (name + ".jsonl")

    def rows(self, name: str) -> Iterator[dict]:
        with self.path(name).open(encoding="utf-8") as file:
            for number, line in enumerate(file, 1):
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict):
                        raise ValueError()
                    yield row
                except ValueError as exc:
                    raise ValueError(f"{name}.jsonl {number}행을 확인하세요") from exc

    def save(self, name: str, rows: Iterable[dict]) -> None:
        with atomic(self.path(name)) as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

    def save_categories(self) -> None:
        self.save("categories", ({"name": c} for c in sorted(self.categories)))

    def records(self, name: str = "transactions") -> Iterator[Transaction]:
        previous = None
        for row in self.rows(name):
            tx = Transaction(**row)
            tx.validate(self.categories)
            if name == "transactions" and previous is not None and tx.order() < previous:
                raise ValueError("transactions.jsonl 날짜 정렬을 확인하세요")
            previous = tx.order()
            yield tx

    def write(self, records: Iterable[Transaction], name: str = "transactions") -> None:
        self.save(name, (asdict(tx) for tx in records))

    def backup(self) -> Path:
        path = self.root / datetime.now().strftime("backup-%Y%m%d-%H%M%S-%f.zip")
        with ZipFile(path, "x", ZIP_DEFLATED) as archive:
            for name in self.names:
                archive.write(self.path(name), self.path(name).name)
        return path
