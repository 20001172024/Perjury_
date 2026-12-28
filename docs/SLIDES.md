# Slides

Every number comes from `eval/results/summary.csv` or `meta.json`
(`python -m eval.benchmark`, 200 runs per setting, seeds 5000 to 5199).

---

## Title

**Perjury**
Hacked machines lie. Their neighbours don't.

Dunesday, Track 1: Project Doomsday. Solo project.
*All results use simulated data.*

---

## 1. Problem Statement

**When a machine is hacked, its own logs are the first thing you can't trust.**

- Attackers delete the records that would expose them, or invent records that blame someone else.
- Tools that look for known attacks miss new ones.
- Acting on a wrong accusation takes a healthy machine offline, sometimes exactly as the attacker
  intended.

**Visual:** one connection, two log entries, one of them crossed out.

**Say:** Every connection has two ends. You can wipe your own diary, but not your neighbour's.

---

## 2. Proposed Solution & Key Features

**Find the smallest set of liars that explains every contradiction, then test them before acting.**

1. **Compare** both ends' records, allowing for ordinary lost logs.
2. **Accuse** the smallest set of devices that explains the disagreements.
3. **Interrogate** them: do they admit to test traffic, and do they claim traffic on a blocked link?
4. **Appeal:** a device that passes is exonerated, and the verdict is worked out again.
5. **Contain** the guilty in a decoy network, where the attack seems to go on working.

| 200 simulated runs each, 1% lost logs | Perjury | Same verdict, no tests |
|---|---|---|
| Five attackers frame one device: attackers caught | 100% | 0% |
| Innocent devices convicted per run | 0.00 | 1.00 |

**Visual:** screenshot of a frame-up with the framed device exonerated.

**Say:** In a frame-up, the simplest explanation is the wrong one. The tests put that right.
Zero wrong convictions in 200 runs means the true rate is probably below about 1 run in 50.

**Prior art, on the slide:** US patent 10,187,414 compares device reports with network sensors.
ShreySharma07/witness-network cross-checks logs among AI agents. The ingredients exist. We haven't
found this combination elsewhere: smallest-set-of-liars verdict, active interrogation with appeal,
and a decoy network.

---

## 3. Technical Architecture & Technology Stack

```
 Simulated network ──reports──▶ Evidence ──contradictions──▶ Verdict
   (knows the truth)            binomial test +              minimum vertex cover,
        ▲                       false-alarm control          our own exact solver
        │                                                        │ suspects
        │◀────────── bait and silence tests ──────── Interrogation
        │◀────────── move the guilty to the decoy ───────────────┘
```

- **The detector never sees the truth.** It receives only reports and test counts. An automated
  test fails if the detector's code can reach the simulator.
- Backend: Python, FastAPI, WebSocket, NumPy, SciPy. Frontend: React, TypeScript, Vite, d3-force.
- One command, no internet, no database, no language model.
- Slowest verdict in the benchmark: 42 ms.

---

## 4. Challenges Faced During Development

- **The simplest explanation can be a trap.** Three liars make one honest device look guilty. This
  is why no device is convicted without failing a test.
- **Our first attackers were too easy.** Early runs scored close to 100% everywhere, so we added
  careful attackers who lie about only part of their traffic. At 30% Perjury catches 94.5%, at 20%
  58.5%, and at 10% only 2.5%.
- **Our simulator flattered us.** Colluding devices gave each other away through a bug. Once we
  fixed it, Perjury stopped catching them, and that is the honest result.
- **The backup detector believed the liars.** It marked framed devices as unusual because it read
  their accusers' records. It now reads only a device's own reports.
- **Lost logs look like lies.** We allow for them statistically. At 5% loss, five times what the
  engine expects, 3 of 200 honest networks still had an innocent device convicted.

**Visual:** `eval/results/lie_share.png`

---

## 5. Future Scope & Scalability

**What it can't do today**

- Attackers who never touch their logs, or lie only about each other, are never convicted. A
  separate check marks them "unusual" for a person to review.
- Attackers who recognise our tests can pass them: 95.0% caught when half are recognised, none when
  all are.
- Everything so far is simulated.

**Next**

1. Replay recorded flow logs from a small lab network, to replace simulated traffic.
2. Make tests harder to recognise by mixing them into normal traffic.
3. Accept switch and firewall records as extra witnesses, which also covers devices that can't
   report.

**Scale:** the hard step depends on how many devices are in one dispute, not on network size. On
random graphs, every dispute with up to 30 devices was solved exactly. Unresolved ones began to
appear at 40.

**Visual:** `eval/results/awareness.png`

---

## 6. Business Model & Adoption Strategy

*These are proposals. We have no customers or pilots yet.*

**Who it is for:** networks where one team controls most of the machines, such as universities,
hospitals, factories and mid-sized offices.

**How it would be adopted, lowest risk first**

1. **Listen.** Read connection logs the network already keeps. Report contradictions, change nothing.
2. **Ask.** Allow tests on suspects, with a person approving each one.
3. **Act.** Allow automatic moves to the decoy, with one-click release.

**How it would earn:** an open-source core for evidence and verdict. A paid subscription, priced by
number of devices, for interrogation, the decoy network, integrations and support.

**Why step 1 is an easy yes:** it uses logs that already exist and can't take anything offline.

---

## Thank you

**Your turn: pick a device, pick an attack, and see if we catch you.**

Hacked machines lie. Their neighbours don't.
