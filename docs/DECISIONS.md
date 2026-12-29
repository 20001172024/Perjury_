# Decisions

One line each, newest at the bottom of its section. "Hit" marks a real problem met while building.

## Engine
- The engine exchanges plain messages with the outside (records, test replies, orders) and holds no reference to the network, so it cannot peek even by accident.
- `api/trial.py` is the only file that joins simulator and engine; the UI, command line and benchmark all use it, so the demo is the thing that was measured.
- Records wait two match tolerances before being called unmatched, because the other end's clock may be slow.
- Loss estimate is fixed at 1% by default. Interrogation assumes 5%, since a wrong quarantine costs more than a slow one.
- A device must stay suspected for 20 simulated seconds before testing. Hit: without this, the first two ends of a frame-up were tested before the graph had formed.
- Tests run per disputed link (up to 4), and the allowed error is divided between them. Pooling would let one hidden link be diluted by three honest ones.
- Two exonerated devices that contradict each other are reported as a deadlock for a person. Nobody is convicted.
- A component with too many minimum covers is "unresolved", but its devices may still be tested, because a test is harmless and a guess is not.
- A device released by a person is treated as exonerated for 400 simulated seconds, or it would be re-arrested on the same evidence.

## Simulator
- One tick is 5 simulated seconds. Attacks start after 40 ticks of honest traffic.
- The set of compromised devices is fixed for a run. Spreading means attacking new peers, not infecting them, so the score has one clear truth.
- Every compromised device attacks and spreads. Hide, invent and collude only describe what it does to its logs; quiet means none of them.
- The hiding rule matches peer and port in either direction. A bait can therefore arrive *at* the suspect. An attacker that hid only outgoing records would need a different bait.
- `probe_awareness` is drawn once per link tested, not per bait: an attacker that spots a test behaves for all of it. Drawing per bait would flatter our results.
- Inventors in the same group all accuse one victim, which is the hardest case for the graph.
- Honest devices also make occasional one-off connections, so "new peer" alone does not prove anything.
- The controller removes its own baits from ordinary evidence, since it knows it sent them.
- Hit: colluding partners first hid only their own port, so they exposed each other whenever their ports differed. This made collusion look detectable. Fixed so partners cover for each other fully.
- Hit: the first tuning run scored close to 100% everywhere, which meant our attackers were too clumsy to teach us anything. Added `lie_share`, an attacker who lies about only part of its attack traffic, to find where detection breaks.

## Evaluation
- Tuned on seeds 1000 to 1039 only (`eval/results/tuning.csv`). Chose false-alarm level 1%, window 100 s, patience 20 s, 24 baits. The best few settings are within noise of each other; this one ran the fewest tests under heavy log loss and convicted careful attackers faster than 12 baits did.
- Development runs with 200 s windows needed about twice as many tests at 3% loss, because one unlucky burst of lost logs stays in view for longer.
- Baselines are scored once, on the final evidence of a run nobody interfered with. Perjury is scored live and charged for every conviction it ever makes, so the comparison leans in the baselines' favour.
- Intervals resample whole runs, since devices in one run are not independent. When every run agrees, an exact interval is used instead.
- Hit: the fallback marked framed devices as unusual, because it believed the accusers' invented records. It now reads only a device's own reports.
- Blaming the most contradicted device names one device by definition, so its detection rate falls as attackers are added. Kept because it is the obvious simple method.
- The README results table is written by `eval/report.py`, and a test fails if it drifts from the benchmark output.

## Interface
- The look is a court transcript: numbered-paper margin rule and typewriter face for the record only, plain sans serif for everything else. Light background, because projectors wash out dark ones.
- The map is laid out once and then stays still, so movement always means something happened.
- The server withholds the judge's choice until the verdict is in. The browser never receives it, so there is nothing to find in developer tools. A test checks this for every attack.
- A round ends 60 simulated seconds after the court falls quiet with a conviction, or after 10 simulated minutes.
- Hit: the decoy panel first said "0 real devices reached" as fixed text. It is now measured by the simulator.
- Hit: the network drawing stretched its own container and pushed the reveal button under the court record. Drawings are now positioned so they cannot affect layout.
- `web/dist` is committed, so the demo laptop needs neither Node nor internet.

## Live network
- Asked for after the simulator was finished, so this branch goes beyond the "simulation only" rule: it captures real packets, but only inside an isolated Docker network, and there is still no malware.
- Control messages use Docker's stdin and stdout. This keeps them out of the evidence and also works where the host can't reach container addresses.
- Devices have no firewall rights. The controller enters separately, so a hacked device can't undo a block.
- A record is written when the second handshake packet is seen, because each end sees it exactly once and it proves both took part.
- Only baits whose handshake completed count as trials, and baits wait while another test blocks the link.
- Hit: tcpdump exited at once inside a container with no capabilities. It needs to switch user, so two were added back.
- Hit: the decoy first dropped the guilty device's connections instead of answering them, because redirected packets still look as if they leave by the old interface.
- Hit: the first 40 rounds showed two connections escaping a decoy. Replays didn't repeat it. The likely cause was then reproduced: a handshake cut in half by the firewall is resent after 7 and 15 seconds, and the agent reported each resend as a new connection. Resends are now recognised by sequence number, and 40 new rounds were run on new seeds. The first run is kept.
