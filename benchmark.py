"""별도 임시 장부에서 명령마다 새 Python 프로세스의 시간과 최대 RSS를 측정한다."""
import argparse
import csv
import json
import platform
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

# macOS의 ru_maxrss 단위는 바이트, Linux는 KiB다.
WORKER = """
import resource, sys
from budget_app.cli import main
status = main()
print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, file=sys.stderr)
raise SystemExit(status)
"""


def measure(root: Path, *args: str) -> tuple[float, float, str]:
    start = perf_counter()
    run = subprocess.run(
        [sys.executable, "-B", "-c", WORKER, "-data-dir", str(root), *args],
        cwd=Path(__file__).resolve().parent, capture_output=True,
        encoding="utf-8", check=True,
    )
    elapsed = perf_counter() - start
    divisor = 1024 ** 2 if sys.platform == "darwin" else 1024
    return elapsed, int(run.stderr.strip().splitlines()[-1]) / divisor, run.stdout


def benchmark(count: int, repeats: int) -> None:
    results: dict[str, list[tuple[float, float]]] = {}
    with TemporaryDirectory() as folder:
        source = Path(folder) / "input.csv"
        with source.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["date", "type", "category", "amount", "memo", "tags"])
            for i in range(count):
                writer.writerow([f"2024-01-{i % 28 + 1:02}", "expense", "food", 1000,
                                 f"점심 {i}", "meal,test"])
        for attempt in range(repeats):
            root = Path(folder) / str(attempt)
            for command in [
                ("import", "-from", str(source)),
                ("list", "-limit", "20"),
                ("summary", "-month", "2024-01"),
                ("export", "-month", "2024-01", "-out", str(root / "out.csv")),
            ]:
                seconds, rss, output = measure(root, *command)
                name = command[0]
                expected = {"import": f"imported={count},", "summary": f"총 지출 {1000*count}원",
                            "export": f"({count}건)"}
                if name == "list":
                    if output.count("TX-") != min(count, 20):
                        raise RuntimeError("목록 건수 불일치")
                elif expected[name] not in output:
                    raise RuntimeError(output)
                results.setdefault(name, []).append((seconds, rss))
                print(f"{attempt+1} {name}: {seconds:.3f}s {rss:.2f} MiB", flush=True)
            with (root / "transactions.jsonl").open(encoding="utf-8") as file:
                first_id = json.loads(next(file))["id"]
            seconds, rss, _ = measure(root, "update", "-id", first_id, "-amount", "2000")
            with (root / "transactions.jsonl").open(encoding="utf-8") as file:
                first = json.loads(next(file))
                if first["id"] != first_id or first["amount"] != 2000:
                    raise RuntimeError("수정 결과 불일치")
            results.setdefault("update", []).append((seconds, rss))
            print(f"{attempt+1} update: {seconds:.3f}s {rss:.2f} MiB", flush=True)
    print("명령 | 시간 중앙값(s) | 최대 RSS 중앙값(MiB)")
    for name, samples in results.items():
        times, peaks = zip(*samples)
        print(f"{name} | {median(times):.3f} | {median(peaks):.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if sys.platform not in ("darwin", "linux") or min(args.rows, args.repeats) < 1:
        parser.error("macOS 또는 Linux에서 양수 건수와 반복 횟수를 지정하세요")
    print(platform.system(), platform.machine(), platform.python_version(), args.rows, args.repeats)
    benchmark(args.rows, args.repeats)
