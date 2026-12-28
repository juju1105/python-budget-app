import csv
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from budget_app.cli import main
from budget_app.service import FIELDS


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.tx = self.root / "transactions.jsonl"

    def call(self, args, data="", error=False):
        out = io.StringIO()
        argv = ["app", "-data-dir", str(self.root), *args.split()]
        with patch.object(sys, "argv", argv), patch.object(sys, "stdin", io.StringIO(data)):
            with redirect_stdout(out), redirect_stderr(out):
                status = main()
        self.assertEqual(status != 0, error, out.getvalue())
        if error:
            self.assertIn("[힌트]", out.getvalue())
        return out.getvalue()

    def add(self, date="2024-01-31", cmd="add"):
        return self.call(cmd, f"{date}\nexpense\nfood\n150\n점심, 식사\na,b\n").split("id=")[1].strip()

    def test_crud(self):
        first = self.add()
        second = self.add("2024-01-02")
        self.assertIn(first, self.call("list --limit 1"))
        self.call(f"update -id {second} -date 2024-02-01 -amount 200")
        self.assertIn(second, self.call("list -limit 1"))
        found = self.call("search -from 2024-01-31 --to 2024-01-31 -type expense -category food -tag b -q 점심")
        self.assertIn(first, found)
        self.assertNotIn(second, found)
        self.call("category remove -name food", error=True)
        self.call(f"delete --id {first}")
        self.call(f"update -id {first} -amount 5", error=True)
        self.call(f"delete -id {first}", error=True)

    def test_budget(self):
        self.call("category add", "교육\n")
        self.assertIn("교육", self.call("category list"))
        self.call("category remove -name 교육")
        self.add()
        self.call("budget set --month 2024-01 --amount 100")
        self.assertIn("100원", self.call("budget get -month 2024-01"))
        result = self.call("summary -month 2024-01 -top 1")
        for value in ("잔액 -150원", "150.0%", "초과", "food 150원"):
            self.assertIn(value, result)
        self.assertIn("데이터 없음", self.call("summary -month 2025-01"))

    def test_safe_failure(self):
        identifier = self.add()
        old = self.tx.read_bytes()
        for field in ("date 2024-02-30", "type other", "amount 0", "amount -1", "category x"):
            self.call(f"update -id {identifier} -{field}", error=True)
        with patch("os.replace", side_effect=OSError("쓰기 실패")):
            self.call(f"delete -id {identifier}", error=True)
        self.assertEqual(old, self.tx.read_bytes())

    def test_repeat_and_backup(self):
        rule = self.add(cmd="repeat add")
        self.assertIn("1건", self.call("repeat run -month 2024-02"))
        self.assertIn("0건", self.call("repeat run -month 2024-02"))
        self.assertIn("2024-02-29", self.call("list"))
        self.call(f"repeat remove -id {rule}")
        self.call("backup")
        with ZipFile(next(self.root.glob("*.zip"))) as z:
            self.assertEqual(z.read(self.tx.name), self.tx.read_bytes())
            self.assertEqual(len(z.namelist()), 4)

    def test_csv(self):
        self.add()
        path = self.root / "ledger.csv"
        self.call(f"export -out {path}", error=True)
        self.call(f"export -out {path} -month 2024-01")
        self.call(f"export -out {path} -month 2024-01", error=True)
        with path.open(encoding="utf-8") as file:
            self.assertEqual(next(csv.DictReader(file))["tags"], "a,b")
        self.call(f"import --from {path}")
        old = self.tx.read_bytes()
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(FIELDS[:4])
            for i in range(2001):
                writer.writerow([f"2024-01-{1+i%28:02}", "income", "salary", 10])
        valid = path.read_bytes()
        path.write_bytes(valid + b"bad,income,salary,0\n")
        self.call(f"import -from {path}", error=True)
        self.assertEqual(old, self.tx.read_bytes())
        path.write_bytes(valid)
        self.call(f"import -from {path}")
        self.assertIn("잔액 19710원", self.call("summary -month 2024-01"))
