import { useEffect, useState } from "react";
import { clockText, send, type Options, type Snapshot } from "./api";

interface Props {
  state: Snapshot;
  options: Options;
  onJudge: () => void;
  onProblem: (message: string) => void;
}

export function Controls({ state, options, onJudge, onProblem }: Props) {
  const [seed, setSeed] = useState(String(state.seed));
  const [loss, setLoss] = useState(state.loss);
  useEffect(() => { setSeed(String(state.seed)); setLoss(state.loss); }, [state.seed, state.loss]);

  const attempt = (path: string, body: object) =>
    send(path, body).catch((e: Error) => onProblem(e.message));
  const reset = () =>
    attempt("reset", { seed: Number(seed) || 0, loss, awareness: state.awareness });

  return (
    <header className="controls">
      <h1>Perjury</h1>
      <div className="playback">
        <button className="play" onClick={() => attempt("control", { running: !state.running })}>
          {state.running ? "Pause" : "Start"}
        </button>
        <time aria-label="Simulated time">{clockText(state.clock)}</time>
        <div className="tabs" role="group" aria-label="Speed">
          {options.speeds.map((s) => (
            <button key={s} aria-pressed={s === state.speed}
              onClick={() => attempt("control", { speed: s })}>{s}x</button>
          ))}
        </div>
      </div>
      <form className="setup" onSubmit={(e) => { e.preventDefault(); reset(); }}>
        <label>Seed
          <input inputMode="numeric" pattern="[0-9]{1,6}" title="A number up to 6 digits"
            required value={seed} onChange={(e) => setSeed(e.target.value)} />
        </label>
        <label>Lost logs
          <select value={loss} onChange={(e) => setLoss(Number(e.target.value))}>
            {[0, 0.01, 0.02, 0.03, 0.04, 0.05].map((x) => (
              <option key={x} value={x}>{Math.round(x * 100)}%</option>
            ))}
          </select>
        </label>
        <button type="submit">Reset</button>
      </form>
      <div className="cases">
        <select aria-label="Run a demo case" value="" onChange={(e) =>
          attempt("attack", { scenario: e.target.value, secret: false })}>
          <option value="" disabled>Run a demo case</option>
          {options.attacks.map((a) => <option key={a.id} value={a.id}>{a.title}</option>)}
        </select>
        <button className="primary" onClick={onJudge}>Judge mode</button>
      </div>
    </header>
  );
}
