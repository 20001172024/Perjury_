# Three-minute demo

Fixed seed 7, 1% lost logs. The timings below come from `python cli.py frame --device Laptop-7`
and will be the same every time.

## Before you go on

1. `python run.py`, open http://localhost:8000 in a browser at 1280x720, full screen.
2. Check seed is 7 and lost logs is 1%, then press Reset. Set speed to 1x.
3. In a second terminal, have this ready but not run: `python cli.py frame --device Laptop-7`
4. Turn Wi-Fi off. It proves the point and removes a risk.

## Script

**0:00 The idea.** Screen: quiet network.
"Hacked machines lie. Their neighbours don't. Every connection has two ends, and both ends
write it down. If a hacked device hides or invents a record, the other end disagrees. We look
for the disagreement, not for known attacks. Everything you see is simulated."

**0:25 A frame-up.** Judge mode, choose Frame-up and Laptop-7, then Seal my choice.
"This is the hard case: three hacked machines accuse one honest one. I have sealed that choice.
The detector cannot see it, and there is a test in the repo that enforces this."

**0:45 The wrong suspect.** Laptop-3 turns red as prime suspect (simulated 03:35). Click it.
"The simplest explanation says Laptop-3 is lying. A system that stopped here would now
quarantine an innocent machine. Here is its testimony next to its neighbours'."

**1:05 The interrogation.** Laptop-3 is under test, then links show as blocked.
"So we test it. First we send it copies of the disputed traffic: does it admit to them? Then we
block those links: does it still claim traffic? It passes both."

**1:30 The appeal.** Laptop-3 turns green (06:05). Three devices become prime suspects.
"It is exonerated, and that changes the verdict. If Laptop-3 is honest, everyone who contradicts
it is lying."

**1:55 The sentence.** Three guilty verdicts (08:35). The decoy opens beside the map.
"They claimed traffic on links we had blocked. They now live in a decoy. This one believes it is
breaching devices. In the real network it has reached none since the verdict."

**2:20 The reveal.** Open the sealed choice.
"Three hacked, three caught, and the framed machine was not convicted."

**2:35 What it cannot do.** Open "How well does it work?".
"These come from our benchmark on seeds we never tuned on. An attacker who never touches its
logs is not caught, and one who recognises our tests can pass them. We show both."

**2:50 Close.** "Your turn: pick any device and any attack."

At 1x, counting from the moment you seal the choice: prime suspect after 3 seconds, exonerated
after 33, guilty after 63, and the reveal button at about 75. If you fall behind, press Pause. If
you are ahead, switch to 2x.

## If a judge plays

- Hide on any device is the quickest round.
- Quiet and Collude are the ones Perjury loses. Say so before the reveal. A round it cannot
  win ends by itself after 10 simulated minutes, which is 2 minutes at 1x or 15 seconds at 8x. Switch to 8x for these.
- No attack should end with nobody convicted.

## If something breaks

| Problem | Do this |
|---|---|
| Page says the connection was lost | Restart `python run.py`. The page reconnects by itself. |
| Port 8000 is taken | `python run.py --port 8010` |
| The browser will not cooperate | Run the command-line version from step 3. Same case, same verdicts. |
| The laptop dies | Show the charts in `eval/results/` and `docs/SLIDES.md` from another machine. |
