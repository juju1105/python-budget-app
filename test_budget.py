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

    def command(self, *args, status=0, data=""):
        import subprocess
        result = subprocess.run(
            [sys.executable, "-B", "-m", "budget_app", "-data-dir", str(self.root), *args],
            input=data, text=True, capture_output=True, cwd=Path(__file__).parent,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_restart(self):
        first = self.command("add", data="2024-01-15\nexpense\nfood\n15000\n점심\nmeal\n")
        identifier = first.stdout.split("id=")[1].strip()
        self.assertTrue(identifier.startswith("TX-"))
        self.command("budget", "set", "-month", "2024-01", "-amount", "15000")
        self.assertIn(identifier, self.command("list", "-limit", "1").stdout)
        summary = self.command("summary", "-month", "2024-01").stdout
        self.assertIn("100.0%", summary)
        self.assertNotIn("초과", summary)

    def test_csv_mixed_modes(self):
        self.add()
        original = self.tx.read_bytes()
        path = self.root / "mixed.csv"
        path.write_text("date,type,category,amount\n2024-01-02,expense,food,5000\n"
                        "2024-01-03,expense,food,0\n2024-01-04,income,salary,20000\n"
                        "2024-02-30,expense,food,10\n2024-01-06,expense,food\n",
                        encoding="utf-8-sig")
        args = ("import", "--from", str(path))
        strict = self.command(*args, status=1)
        self.assertIn("imported=0, valid=2, failed=3", strict.stderr)
        self.assertEqual(original, self.tx.read_bytes())
        mixed = self.command(*args, "--partial", status=3)
        self.assertIn("imported=2, skipped=3", mixed.stdout)
        for line in (3, 5, 6):
            self.assertIn(f"CSV {line}행", mixed.stderr)
        self.assertIn("실패한 행만", mixed.stderr)
        rows = self.call("list")
        self.assertEqual(rows.count("TX-"), 3)
        self.assertLess(rows.index("2024-01-04"), rows.index("2024-01-02"))

    def test_partial_unsafe_files(self):
        self.add()
        original = self.tx.read_bytes()
        path = self.root / "bad.csv"
        header = b"date,type,category,amount\n"
        good = b"2024-01-01,expense,food,1\n"
        for content in [header + b"2024-01-01,expense,nope,1\n",
                        header + good + b'"missing quote', header + good + b"\xff",
                        b"date,type,category,amount,amount\n"]:
            with self.subTest(content=content):
                path.write_bytes(content)
                result = self.command("import", "-from", str(path), "-partial", status=1)
                self.assertIn("[힌트]", result.stderr)
                self.assertEqual(original, self.tx.read_bytes())

    def test_partial_atomic_failure(self):
        self.add()
        old = self.tx.read_bytes()
        path = self.root / "mixed.csv"
        path.write_text("date,type,category,amount\n2024-01-01,expense,food,1\n"
                        "2024-01-01,expense,food,0\n", encoding="utf-8")
        import os
        real_replace = os.replace

        def fail_commit(src, dst):
            if Path(dst) == self.tx:
                raise PermissionError("교체 실패")
            return real_replace(src, dst)

        with patch("os.replace", side_effect=fail_commit):
            out = self.call(f"import -from {path} -partial", error=True)
        self.assertNotIn("[부분 완료]", out)
        self.assertEqual(old, self.tx.read_bytes())

    def test_status_and_hints(self):
        self.assertIn("YYYY-MM-DD", self.command("add", data="2024-02-30\n", status=1).stderr)
        self.assertIn("쉼표", self.command("list", "-limit", "0", status=1).stderr)
        self.assertIn("경로", self.command("import", "-from", str(self.root / "absent"), status=1).stderr)
        self.assertIn("-help", self.command("delete", status=2).stderr)
        self.assertIn("입력 중단", self.command("add", status=130).stderr)
        self.assertIn("partial", self.command("import", "-help").stdout)

    def test_list_stops_at_limit(self):
        self.add()
        with self.tx.open("a", encoding="utf-8") as file:
            file.write("bad json\n")
        self.assertIn("점심", self.call("list -limit 1"))
        self.assertIn("2행", self.call("list -limit 2", error=True))

    def test_menu_partial(self):
        path = self.root / "test.csv"
        path.write_text("date,type,category,amount\n2024-01-30,expense,food,10\n"
                        "2024-01-31,expense,food,0\n", encoding="utf-8")
        default = self.command(data=f"9\n{path}\n\n0\n")
        self.assertIn("등록 취소", default.stderr)
        self.assertEqual(self.tx.read_bytes(), b"")
        opted_in = self.command(data=f"9\n{path}\ny\n2\n\n0\n")
        self.assertIn("imported=1, skipped=1", opted_in.stdout)
        self.assertIn("2024-01-30", opted_in.stdout)

    def test_multi_run_order(self):
        from budget_app.storage import Repository
        path = self.root / "large.csv"
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(FIELDS[:5])
            for i in range(16001):
                writer.writerow([f"2024-01-{i%28+1:02}", "expense", "food", 1, str(i)])
        result = self.command("import", "-from", str(path))
        self.assertIn("imported=16001", result.stdout)
        expected = sorted(range(16001), key=lambda i: (i % 28, i), reverse=True)
        self.assertEqual([int(t.memo) for t in Repository(self.root).records()], expected)

    def test_four_files_across_processes(self):
        import json

        self.command("category", "add", "-name", "cafe")
        added = self.command("add", data="2024-01-15\nexpense\ncafe\n15000\n점심\nmeal\n")
        tx_id = added.stdout.split("id=")[1].strip()
        self.command("budget", "set", "-month", "2024-01", "-amount", "14000")
        rule = self.command("repeat", "add", data="2024-01-31\nexpense\ncafe\n5000\n간식\n\n")
        rule_id = rule.stdout.split("id=")[1].strip()

        def rows(name):
            with (self.root / f"{name}.jsonl").open(encoding="utf-8") as file:
                return [json.loads(line) for line in file]

        self.assertIn({"name": "cafe"}, rows("categories"))
        self.assertEqual(rows("transactions")[0]["id"], tx_id)
        self.assertEqual(rows("budgets"), [{"month": "2024-01", "amount": 14000}])
        self.assertEqual(rows("rules")[0]["id"], rule_id)
        self.assertIn("cafe", self.command("category", "list").stdout)
        found = self.command("search", "-category", "cafe").stdout
        self.assertIn(tx_id, found)
        self.assertIn("15000", found)
        self.assertIn("14000원", self.command("budget", "get", "-month", "2024-01").stdout)
        self.assertIn(rule_id, self.command("repeat", "list").stdout)
        self.assertIn("초과 1000원", self.command("summary", "-month", "2024-01").stdout)

        # 실제 거래가 없어도 반복 규칙이 참조하는 카테고리는 보호한다.
        self.command("delete", "-id", tx_id)
        blocked = self.command("category", "remove", "-name", "cafe", status=1)
        self.assertIn("사용 중", blocked.stderr)
        self.assertEqual(blocked.stdout, "")
        self.assertIn({"name": "cafe"}, rows("categories"))
        self.command("repeat", "remove", "-id", rule_id)
        self.command("category", "remove", "-name", "cafe")
        self.assertNotIn({"name": "cafe"}, rows("categories"))
