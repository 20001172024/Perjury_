"""Step 1: do two containers describe one real connection the same way?

    python -m live.step1
"""

import time

from engine.evidence import match_records
from engine.messages import Record
from live.cluster import Cluster, build_image


def main() -> None:
    build_image()
    cluster = Cluster(["Laptop-1", "Server-1"], [443])
    try:
        cluster.agents["Laptop-1"].send({"connect": [[cluster.ips["Server-1"], 443, 0, "check"]]})
        time.sleep(1.5)
        heard = cluster.heard(cluster.from_agents)
    finally:
        cluster.close()
    for name, arrived, message in heard:
        late = f", arrived {1000 * (arrived - message['time']):.1f} ms after"
        print(name, message, late)
    raw = [(n, m) for n, _, m in heard if m["kind"] == "record"]
    records = [Record(n, cluster.names[m["peer"]], m["direction"], m["port"], 0, m["time"])
               for n, m in raw]
    started = [r for r in records if r.direction == "out"]
    received = [r for r in records if r.direction == "in"]
    matched, *unmatched = match_records(started, received, 0.15, settled_before=time.time())
    same = len({m["client_port"] for _, m in raw}) == 1
    passed = len(records) == 2 and len(matched) == 1 and not any(unmatched) and same
    if passed:
        print(f"PASS: 1 connection, 2 reports, 1 match, clocks "
              f"{1e6 * abs(started[0].time - received[0].time):.0f} microseconds apart")
    else:
        raise SystemExit("FAIL: the two reports do not match")


if __name__ == "__main__":
    main()
