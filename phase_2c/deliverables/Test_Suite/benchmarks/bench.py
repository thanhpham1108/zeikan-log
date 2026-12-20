"""Local benchmark. Use PYTHONPATH=src python ../Test_Suite/benchmarks/bench.py from Decision_Engine."""

import gc
import json
import math
import platform
import socket
import statistics
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from unittest.mock import patch

import psutil
from decision_engine.codec import read
from decision_engine.engine import Engine, Snapshot

folder = Path(__file__).resolve().parents[1]
case = read(folder.parent / "Decision_Engine/examples/import_case.json")
process = psutil.Process()


def stats(times):
    return {
        "n": len(times),
        "median_ms": round(statistics.median(times), 4),
        "p95_ms": round(sorted(times)[math.ceil(len(times) * 0.95) - 1], 4),
        "ms": [round(x, 4) for x in times],
    }


def timed(fn):
    t = time.perf_counter_ns()
    v = fn()
    return (time.perf_counter_ns() - t) / 1e6, v


def mib():
    return round(process.memory_info().rss / 2**20, 1)


def run():
    times = []
    for _ in range(3):
        gap, s = timed(Snapshot)
        times.append(gap)
        del s
        gc.collect()
    engine = Engine(cache_size=0)
    s = engine.snapshot
    codes = sorted(s.hs)
    results = dict(
        python=sys.version,
        system=platform.platform(),
        cpu=platform.machine(),
        cores=psutil.cpu_count(),
        ram_mib=round(psutil.virtual_memory().total / 2**20),
        snapshot_load=stats(times),
        hs=len(codes),
        snapshot=s.identity,
        build=engine.build,
        regulatory_versions_in_period=sum(r.effective(date(2026, 12, 14)) for r in s.regulations),
        technical=len(s.tech),
        mappings=sum(map(len, s.mapping.values())),
        rows=[],
    )
    case["facts"] = {
        "standard_customs_dossier": True,
        "buyer_must_pay": True,
        "invoice_absent": False,
        "inward_processing_foreign_principal": False,
    }
    for count in (1, 10, 100, 1000):
        for pattern in ("repeated", "distinct"):
            data = {
                **case,
                "items": [
                    dict(
                        item_id=f"I{j:04d}",
                        hs_code=codes[(j * 11 if pattern == "distinct" else 0)],
                        line_number=str(j + 1),
                        origin_country="US",
                    )
                    for j in range(count)
                ],
            }
            n = 15 if count <= 10 else 7 if count == 100 else 5
            times = []
            peak = mib()
            for _ in range(n):
                gc.collect()
                ms, d = timed(lambda data=data: engine.evaluate(data))
                times.append(ms)
                peak = max(peak, mib())
                assert (
                    len(d.evaluated_items) == count
                    and d.audit["lookup_hits"] + d.audit["lookup_misses"] == count
                )
                a = d.audit
                del d
            row = dict(
                size=count,
                pattern=pattern,
                **stats(times),
                rss_after_max_mib=peak,
                conditions=a["conditions_evaluated"],
                rule_visits=a["regulatory_evaluations"],
                hit_rate=a["lookup_hits"] / count,
            )
            results["rows"].append(row)
            print(count, pattern, row["median_ms"], row["p95_ms"], peak, flush=True)
    from decision_engine.models import Case
    from decision_engine.trace import Run

    cold = []
    warm = []
    for i in range(30):
        r = Run(Case.model_validate(case), s)
        sample = codes[i * 200 : i * 200 + 1000]

        def batch(r=r, sample=sample):
            return [r.look(x, s.version) for x in sample]

        t1, a = timed(batch)
        t2, b = timed(batch)
        assert a == b and r.ref_hits == 1000
        cold.append(t1)
        warm.append(t2)
    results["lookup_1000"] = {"first": stats(cold), "warm": stats(warm)}
    return results


if __name__ == "__main__":
    with patch.object(socket.socket, "connect", side_effect=AssertionError("No network")) as sock:
        result = run()
        result.update(
            external_connect_attempts=sock.call_count,
            llm_calls=0,
            description_vi="Lô giả lập, hồ sơ thường và cảnh báo giấy phép/cấm. Nạp ba lần cùng tiến trình. Không tính xuất JSON, ghi tệp hay thời gian tải dữ liệu vào lượt đánh giá. P95 theo hạng gần trên. RSS đo ngay sau từng lần chạy.",
        )
    if sys.platform == "darwin":
        result["cpu"] = subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip()
    (folder / "reports/benchmark.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
