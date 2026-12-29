# The live network

`live/` replaces the simulated network with 8 Docker containers. The connections, packet capture,
log reports, bait tests and link blocks are real. The attackers are scripted by us, and there is no
malware. The detector in `engine/` is the same code, unchanged.

## Run it

You need Docker with Linux containers, plus the normal Python setup. Building the image needs
internet once. After that it runs offline.

```bash
.venv/bin/python -m live.cli frame --device Laptop-3
```

| Command | What it does |
|---|---|
| `python -m live.step1` | Two containers, one connection, do the reports match? |
| `python -m live.measure --runs 8 --at-once 4` | Measures honest log loss |
| `python -m live.cli hide` | One round with its court record |
| `python -m live.benchmark` | The 40 test rounds, about 20 minutes |
| `PERJURY_LIVE=1 python -m pytest tests/test_live.py` | Tests that start containers |

## What is real and what is scripted

| Part | How it works |
|---|---|
| Traffic | Real TCP connections between containers, planned from a seed |
| Records | Each container runs `tcpdump` on its own interface and reports each handshake it sees |
| Hide | The device leaves out reports that match a peer and port. The connection still happens |
| Invent | The device adds a report of a connection that never happened |
| Attack | A bare connection to an unusual port. Nothing is sent and nothing is exploited |
| Bait test | The controller opens a real connection from the peer's address |
| Silence test | `iptables` drops the link's packets inside the suspect's network |
| Decoy | `iptables` sends the guilty device's connections back to itself. They succeed, but never leave |

**Isolation.** The Docker network is created with `--internal`, so containers reach only each other.
No ports are opened on the host, because control messages travel over `docker` stdin and stdout. A
device has no firewall rights. The controller enters with a separate privileged process, so a hacked
device can't undo a block.

## Timing settings changed

The simulator can skip through time and real connections can't. One tick is 0.5 real seconds instead
of 5 simulated ones, so every detector setting measured in seconds is divided by 10. Nothing else in
the detector's settings differs, and a test checks this.

| Setting | Simulator | Live |
|---|---|---|
| Tick length | 5 s | 0.5 s |
| `match_tolerance` | 1.5 s | 0.15 s |
| `window` | 100 s | 10 s |
| `patience` | 20 s | 2 s |
| `exoneration` | 400 s | 40 s |
| `learning_period` | 150 s | 15 s |

Two settings exist only here. The controller waits 1 second after the last bait for reports to
arrive, and a connection attempt gives up after 0.4 seconds. The number of baits, the number of
silence trials, the error levels and the 1% loss estimate are the same as in the simulator.

## Differences from the simulator

- **Undelivered baits don't count.** Only a bait whose handshake completed is a trial. Baits also wait
  while another test blocks the same link. Otherwise a blocked link would look like a lie.
- **Late reports aren't lies.** In a silence test, a report counts only if the connection is dated
  after the block took effect.
- **No sizes.** A handshake doesn't show how much data follows, so sizes are recorded as 0 and baits
  don't copy them.
- **Fewer devices.** There are 8 instead of 24, so segments are small and the "unusual behaviour"
  label means little here.

## Results

**Honest log loss, measured first** (`python -m live.measure --runs 8 --at-once 4`): 0 of 22,830
reports missing, so below 0.016% with 95% confidence. The detector still assumes 1%.

**Forty rounds** (`python -m live.benchmark`, seeds 7100 to 7139). Each lasted 100 real seconds. The
mix was fixed in advance and no round was retried.

| Rounds | Fully correct | Hacked devices caught | Innocent convicted | Median time to convict |
|---|---|---|---|---|
| 20 honest | 20 (no contradictions at all) | none to catch | 0 | |
| 7 hide | 7 | 7 of 7 | 0 | 9.0 s |
| 6 invent | 6 | 6 of 6 | 0 | 18.0 s |
| 7 frame-up, 3 attackers each | 7 | 21 of 21 | 0 | 34.0 s |

No round broke, no tick ran late, 0 of 100,758 honest reports were missing, and nothing escaped a
decoy. Raw data is in `live/results/`.

**How much this proves.** These are small samples. With 0 wrong convictions in 20 honest rounds, the
true rate could still be as high as 17%. With 7 of 7 correct, the true success rate could be as low
as 59%. The attackers also lie about everything, which is the easy case.

**The first run had a fault.** An earlier 40 rounds (seeds 7000 to 7039, kept in
`live/results/first_run/`) also got every verdict right, but recorded two connections escaping a
decoy in one frame-up. Four replays of that round did not repeat it. The likely cause was reproduced
separately: when the firewall cuts a handshake in half, the other end resends its packet after 7 and
15 seconds, and our reporting code logged each resend as a new connection. That was fixed, and the 40
rounds above were run afterwards on new seeds.

## Limits

- All containers share one computer and one clock, so reports are almost never lost or out of step.
  Real networks lose logs and drift. This setup can't show how the detector copes with that.
- The attackers follow our script and lie about everything they do. They don't try to recognise tests
  or attack the reporting itself. In the simulator, careful attackers often escape.
- A bait is sent from inside the peer's container. On a real network the controller would need
  switches that let it do the same.
- The decoy only answers connections. A skilled attacker would notice.
- A record comes from the second handshake packet. An attacker that forges packets could fake one, and
  we don't test that.
- Collude and quiet can be started here, but weren't part of the test rounds.
- The interface still runs on the simulator.
