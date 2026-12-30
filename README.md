# Perjury

**Hacked machines lie. Their neighbours don't.**

Perjury finds compromised devices by looking for contradictions between what devices say about
each other, not by looking for known attacks. Every connection has two ends, and both ends log
it. If a hacked device hides or invents a record, the other end's record disagrees. Perjury finds
the smallest set of liars that explains the disagreements, tests the suspects, and moves
confirmed liars into a decoy network.

Built solo with assistance from AI for the Dunesday hackathon (IGDTUW), Track 1: Project Doomsday.

> **The app and the main results are simulated.** There is also a small [live
> network](docs/LIVE.md) of 8 Docker containers with real connections and real packet capture, kept
> inside an isolated Docker network. There is no real malware or scanning anywhere, and no result
> comes from a real-world network.

## Run it

You need Python 3.11 or newer. The built interface is included, so Node is not required.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python run.py
```

Open http://localhost:8000. After installing, it runs with no internet connection. On Windows,
use `.venv\Scripts\` in place of `.venv/bin/`. To rebuild the interface (Node 20.19 or newer),
add `--build`.

There is also a command-line version:

```bash
.venv/bin/python cli.py frame --seed 7
```

To run the tests, install the development requirements, then run pytest:

```bash
.venv/bin/pip install -r requirements-dev.txt
```

```bash
.venv/bin/python -m pytest
```

The tests that start real containers are skipped unless `PERJURY_LIVE=1` is set; see
[`docs/LIVE.md`](docs/LIVE.md).

## How it works

1. **Evidence.** Match the two ends' records one-to-one. Lost logs also cause mismatches, so a
   link only counts as a *contradiction* if it has more mismatches than log loss can explain
   (one-sided binomial test, corrected for testing many links with Benjamini-Hochberg).
2. **Verdict.** In every contradiction, at least one end is lying. A set of liars that explains
   everything is a vertex cover of the contradiction graph. We list every *minimum* cover with
   our own branch and bound solver. In all of them: prime suspect. In some: disputed. In none:
   cleared for now.
3. **Interrogation.** Several liars can frame one honest device, so nobody is convicted on the
   graph alone. The *bait test* sends a suspect copies of the disputed traffic to see if it
   admits to them. The *silence test* blocks a link to see if the suspect still claims traffic.
4. **Appeal.** A device that passes both tests is exonerated for a while and the verdict is
   solved again. Whoever contradicted it now has to be the liar.
5. **Sentence.** A device that fails is moved to a decoy copy of its neighbours, where its attack
   seems to go on working. A person can release it with one click.

Separately, a weak **fallback** marks devices with unusual peers or ports as "unusual". It asks a
person to look and never convicts.

```
sim/      the network, the attackers, the tests, the decoy   (knows the truth)
engine/   evidence, verdict, interrogation, fallback         (never knows the truth)
live/     8 Docker containers in place of sim/, see docs/LIVE.md
api/      joins the two; REST and WebSocket
web/      React interface
eval/     tuning, benchmark, charts, results
tests/    includes a test that fails if engine/ can reach sim/
```

## Results

Each cell shows **hacked devices convicted / innocent devices convicted per run**. There are 200
simulated runs per row on seeds 5000 to 5199. Settings were tuned on seeds 1000 to 1039 only.
Unless stated, 1% of records are lost.

<!-- results:start -->
| Situation | Perjury | Perjury without tests | Blame the most contradicted | Blame anyone with a mismatch |
|---|---|---|---|---|
| Nobody hacked | **n/a / 0.00** | n/a / 0.00 | n/a / 0.00 | n/a / 13.11 |
| Two attackers who hide | **100.0% / 0.00** | 100.0% / 0.00 | 50.0% / 0.00 | 100.0% / 16.38 |
| Two attackers who frame one device | **99.8% / 0.00** | 0.0% / 0.99 | 0.2% / 0.99 | 100.0% / 13.49 |
| Five attackers who frame one device | **100.0% / 0.00** | 0.0% / 1.00 | 0.0% / 1.00 | 100.0% / 13.09 |
| Two attackers who hide and invent | **100.0% / 0.00** | 100.0% / 0.00 | 50.0% / 0.00 | 100.0% / 16.62 |
| Two who only cover for each other | **0.0% / 0.00** | 0.0% / 0.00 | 0.0% / 0.00 | 92.0% / 13.30 |
| Two who never touch their logs | **0.0% / 0.00** | 0.0% / 0.00 | 0.0% / 0.01 | 91.5% / 13.04 |
| Two who lie about 30% of their attack | **94.5% / 0.00** | 66.2% / 0.20 | 36.5% / 0.24 | 100.0% / 15.65 |
| Two who lie about 20% | **58.5% / 0.00** | 48.8% / 0.09 | 34.2% / 0.23 | 99.5% / 15.27 |
| Two who lie about 10% | **2.5% / 0.00** | 5.2% / 0.01 | 13.5% / 0.17 | 99.8% / 14.92 |
| Two who recognise half of all tests | **95.0% / 0.00** | 68.0% / 0.32 | 34.2% / 0.32 | 100.0% / 15.52 |
| Two who recognise 75% of tests | **76.2% / 0.00** | 68.0% / 0.32 | 34.2% / 0.32 | 100.0% / 15.52 |
| Two who recognise every test | **0.0% / 0.00** | 68.0% / 0.32 | 34.2% / 0.32 | 100.0% / 15.52 |
| Two attackers, 5% lost logs (engine assumes 1%) | **99.5% / 0.01** | 71.8% / 0.56 | 39.8% / 0.20 | 100.0% / 20.99 |
| Nobody hacked, 5% lost logs | **n/a / 0.01** | n/a / 0.18 | n/a / 0.58 | n/a / 22.02 |
<!-- results:end -->

95% intervals for every number are in [`eval/results/summary.csv`](eval/results/summary.csv).
Zero mistakes in 200 runs does not mean zero risk: the 95% upper limit is about 1 run in 50.

![Attackers who recognise tests](eval/results/awareness.png)
![Honest networks](eval/results/honest_loss.png)

### Where a simpler method does as well or better

- **Attackers who only hide.** Skipping the tests gives the same accuracy, and faster. The tests
  earn their place when attackers frame others.
- **Attackers who recognise every test.** They pass them all, so Perjury convicts nobody, while the
  version without tests still convicts most of them.
- **Attackers who lie about only 10% of their attack.** Blaming the most contradicted device
  catches more of them, though it also convicts innocent devices.
- **Raw detection rate.** Blaming anyone with a mismatch catches almost everyone, because it
  blames most of the network.

### What to keep in mind

- Perjury is scored live and charged for every conviction it ever makes. The baselines are scored
  once, at the end, on complete evidence. This favours the baselines. "Most contradicted" names
  only one device, so it cannot catch more than half of two attackers.
- Convicting framers is slow. The median is about 5 simulated minutes, against a little over 1
  minute for hiders, because the framed device has to clear its name first.
- Heavy log loss costs tests. When 5% of records are lost but the engine expects 1%, it runs 27
  to 30 tests per run, and it convicted an innocent device in 2 of 200 runs with attackers and 3 of
  200 without.
- Test recognition is drawn separately for each link tested. An attacker with several disputed
  links has to be lucky several times, which helps Perjury.
- The fallback marked every quiet and every colluding attacker in these runs as unusual, but also
  marked an innocent device in 7 to 20 of every 200 runs, depending on the setting. Simulated traffic is far more regular
  than real traffic, so expect worse in practice.

### Verdict speed

Minimum vertex cover is NP-hard, so the solver has a budget and says "unresolved" rather than
guess. The slowest verdict in the benchmark took 42 ms. On random graphs, which are harder than
real contradiction graphs, every dispute with up to 30 devices was solved exactly. Unresolved
disputes began to appear at 40 (`eval/results/solve_time.csv`).

### On real connections

With 8 Docker containers and the same detector, all 40 test rounds ended in the right verdict: 20
honest and 20 with attackers who hide, invent or frame. This is a small sample of easy attackers on
one computer with almost no log loss. [`docs/LIVE.md`](docs/LIVE.md) has the method, the timing
changes, the limits and a fault found in the first run.

### Reproduce

```bash
.venv/bin/pip install -r requirements-dev.txt
```

```bash
.venv/bin/python -m pytest
```

```bash
.venv/bin/python -m eval.benchmark
```

```bash
.venv/bin/python -m eval.charts
```

The benchmark took about 10 minutes on 4 cores. `python -m eval.tune` repeats the tuning and
`python -m eval.solve_time` the solver timing. The seeds, settings and versions used are in
`eval/results/meta.json`.

## Known limits

- An attacker who never tampers with logs creates no contradictions.
- Colluding devices are invisible while they lie only about each other.
- An attacker who recognises probes can pass them.
- Both ends must report logs. Unmanaged devices and outside servers give one side only.
- The main results come from simulated traffic. The live rounds use real connections, but between
  containers on one computer with scripted attackers. Nothing has been tested on a real-world network.
- The bait arrives *at* the suspect. An attacker that hid only the connections it started, and
  not those it received, would need a different bait.
- The set of hacked devices is fixed during a run. Attackers reach new devices but do not infect
  them.

## Prior art

- US patent 10,187,414, "Differential malware detection using network and endpoint sensors",
  compares traffic reported by a device with traffic seen by network sensors.
- [`ShreySharma07/witness-network`](https://github.com/ShreySharma07/witness-network) checks logs
  against each other to expose cover-ups among AI agents.

The ingredients exist. We haven't found this combination elsewhere: smallest-set-of-liars verdict,
active interrogation with appeal, and a decoy network.

## Open-source libraries

FastAPI, Uvicorn, NumPy, SciPy, pytest, HTTPX, Matplotlib, React, Vite, TypeScript, d3-force,
Public Sans and Courier Prime (both SIL Open Font License, bundled through Fontsource). The live
network also uses Docker, Debian, tcpdump and iptables.

Design choices and the problems met along the way are in [`docs/DECISIONS.md`](docs/DECISIONS.md).
