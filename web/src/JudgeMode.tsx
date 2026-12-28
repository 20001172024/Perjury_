import { useState } from "react";
import { send, type Options, type Round } from "./api";
import { Dialog } from "./Dialog";

/** Private panel. Its choices live only here and vanish when it closes. */
export function JudgePanel({ options, onClose }: { options: Options; onClose: () => void }) {
  const [attack, setAttack] = useState("hide");
  const [device, setDevice] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const segments = [...new Set(options.devices.map((d) => d.segment))];
  const chosen = options.attacks.find((a) => a.id === attack)!;

  async function seal() {
    try {
      await send("attack", { scenario: attack, device: device || null, secret: true });
      onClose();
    } catch (error) {
      setProblem((error as Error).message);
    }
  }

  return (
    <Dialog title="Judge mode" onClose={onClose}>
      <p>Only you should see this panel. Pick a device to hack and how it behaves. Your choice
        then leaves the screen until Perjury has reached its verdict.</p>
      <fieldset className="attacks">
        <legend>Attack</legend>
        {options.attacks.map((a) => (
          <label key={a.id}>
            <input type="radio" name="attack" value={a.id} checked={attack === a.id}
              onChange={() => setAttack(a.id)} />
            <span><strong>{a.title}</strong>{a.summary}</span>
          </label>
        ))}
      </fieldset>
      <label className="field">
        Hacked device
        <select value={device} disabled={chosen.attackers === 0}
          onChange={(e) => setDevice(e.target.value)}>
          <option value="">Pick one at random</option>
          {segments.map((segment) => (
            <optgroup key={segment} label={segment}>
              {options.devices.filter((d) => d.segment === segment).map((d) => (
                <option key={d.id}>{d.id}</option>
              ))}
            </optgroup>
          ))}
        </select>
      </label>
      {chosen.attackers > 1 && (
        <p className="hint">This attack needs {chosen.attackers} hacked devices. The others are
          picked at random.</p>
      )}
      {problem && <p className="problem">{problem}</p>}
      <button className="primary" onClick={seal}>Seal my choice and start</button>
    </Dialog>
  );
}

export function Reveal({ round, onClose }: { round: Round; onClose: () => void }) {
  const { hacked = [], caught = [], missed = [], wronged = [], framed = [], suspicious = [] } = round;
  return (
    <Dialog title={headline(round)} onClose={onClose}>
      <dl className="reveal">
        <div>
          <dt>{round.secret ? "The sealed choice" : "The attack"}</dt>
          <dd>
            <strong>{round.scenario}</strong>
            <span>{round.summary}</span>
            <span>Really hacked: {names(hacked)}.</span>
            {framed.length > 0 && <span>Framed: {names(framed)}.</span>}
          </dd>
        </div>
        <div>
          <dt>Perjury's verdict</dt>
          <dd>
            <strong>{caught.length + wronged.length ? `Guilty: ${names([...caught, ...wronged])}`
              : "Nobody convicted"}</strong>
            {missed.length > 0 && <span>Missed: {names(missed)}.</span>}
            {framed.length > 0 && !framed.some((d) => wronged.includes(d)) && (
              <span>Not fooled into convicting {names(framed)}.</span>
            )}
            {wronged.length > 0 && <span>Wrongly convicted: {names(wronged)}.</span>}
            {missed.some((d) => suspicious.includes(d)) && (
              <span>It did mark {names(missed.filter((d) => suspicious.includes(d)))} as unusual,
                which asks a person to look but proves nothing.</span>
            )}
          </dd>
        </div>
      </dl>
      {missed.length > 0 && <p className="hint">{whyMissed(round)}</p>}
    </Dialog>
  );
}

export function headline({ hacked = [], caught = [], missed = [], wronged = [] }: Round): string {
  if (wronged.length) return "Perjury convicted an innocent device";
  if (!hacked.length) return "Correct: nobody was hacked, nobody was convicted";
  if (!missed.length) return "Correct verdict";
  return caught.length ? "Partly right: some attackers got away" : "Perjury missed this one";
}

function whyMissed(round: Round): string {
  if (round.scenario === "Quiet")
    return "A device that never touches its logs creates no contradictions. This is a known limit.";
  if (round.scenario === "Collude")
    return "Devices that lie only about each other agree on the same story. This is a known limit.";
  return "The attacker either passed its tests or was not tested before the time limit.";
}

function names(devices: string[]): string {
  if (!devices.length) return "nobody";
  return new Intl.ListFormat("en").format(devices);
}
