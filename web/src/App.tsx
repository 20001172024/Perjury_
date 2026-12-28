import { useEffect, useState } from "react";
import { get, send, useSnapshot, type Options, type Snapshot } from "./api";
import { CaseFile } from "./CaseFile";
import { Controls } from "./Controls";
import { CourtRecord } from "./CourtRecord";
import { DecoyView } from "./DecoyView";
import { JudgePanel, Reveal } from "./JudgeMode";
import { NetworkMap } from "./NetworkMap";
import { EyeIcon, StatusTag, type Look } from "./status";
import { TrackRecord } from "./TrackRecord";

type Panel = "judge" | "reveal" | "results" | null;

export function App() {
  const { state, connected } = useSnapshot();
  const [options, setOptions] = useState<Options | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [panel, setPanel] = useState<Panel>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    if (connected && !options) get<Options>("options").then(setOptions, () => {});
  }, [connected, options]);
  useEffect(() => {
    if (!problem) return;
    const timer = setTimeout(() => setProblem(null), 6000);
    return () => clearTimeout(timer);
  }, [problem]);

  if (!state || !options) {
    return (
      <main className="waiting">
        <h1>Perjury</h1>
        <p>{connected ? "Opening the case…"
          : "Cannot reach the server. Start it with python run.py. This page will connect by itself."}</p>
      </main>
    );
  }

  const openReveal = () =>
    send("reveal").then(() => setPanel("reveal"), (e: Error) => setProblem(e.message));

  return (
    <div className={connected ? "app" : "app offline"}>
      <Controls state={state} options={options} onJudge={() => setPanel("judge")}
        onProblem={setProblem} />
      {!connected && <p className="notice" role="alert">Connection lost. Showing the last picture
        and trying again.</p>}
      {problem && <p className="notice" role="alert">{problem}</p>}
      <main>
        <div className="stage">
          <Headline state={state} onReveal={openReveal} />
          <div className="networks">
            <section className="real" aria-label="Real network">
              {state.decoy.length > 0 && <h2>Real network</h2>}
              <NetworkMap state={state} selected={selected} onSelect={setSelected} />
            </section>
            {state.decoy.length > 0 && <DecoyView cells={state.decoy} clock={state.clock} />}
          </div>
          <Legend />
        </div>
        {selected
          ? <CaseFile device={selected} clock={state.clock} onClose={() => setSelected(null)} />
          : <CourtRecord events={state.events} onSelect={setSelected} />}
      </main>
      <footer className="disclaimer">
        <span>Simulated data. No real devices, malware or network traffic.</span>
        <button className="quiet-button" onClick={() => setPanel("results")}>
          How well does it work?
        </button>
      </footer>
      {panel === "judge" && <JudgePanel options={options} onClose={() => setPanel(null)} />}
      {panel === "results" && <TrackRecord onClose={() => setPanel(null)} />}
      {panel === "reveal" && state.round?.revealed && (
        <Reveal round={state.round} onClose={() => setPanel(null)} />
      )}
    </div>
  );
}

/** One sentence that says what is going on, for someone who just walked up. */
function Headline({ state, onReveal }: { state: Snapshot; onReveal: () => void }) {
  const { round } = state;
  return (
    <div className="headline" aria-live="polite">
      <p>{story(state)}</p>
      {round && (
        <div className="round">
          {round.decided ? (
            <button className="primary" onClick={onReveal}>
              {round.revealed ? "Show the truth again" : round.secret ? "Open the sealed choice" : "Reveal the truth"}
            </button>
          ) : (
            <span className="sealed">
              {round.secret ? "A judge's choice is sealed" : `Demo case: ${round.scenario}`}
              <progress max={round.limit} value={round.elapsed} aria-label="Time used in this round" />
            </span>
          )}
        </div>
      )}
    </div>
  );
}

function story(state: Snapshot): string {
  const by = (test: (d: Snapshot["devices"][number]) => unknown) =>
    state.devices.filter(test).map((d) => d.id);
  const list = (ids: string[]) =>
    ids.length > 3 ? `${ids.length} devices` : new Intl.ListFormat("en").format(ids);
  const testing = by((d) => d.testing), prime = by((d) => d.status === "prime");
  const guilty = by((d) => d.status === "guilty");
  if (testing.length) return `Somebody is lying. Testing ${list(testing)}.`;
  if (prime.length) return `Prime ${prime.length > 1 ? "suspects" : "suspect"}: ${list(prime)}. Tests come next.`;
  if (by((d) => d.status === "disputed").length) return "Two stories do not match. Working out who could be lying.";
  if (guilty.length) return `Guilty: ${list(guilty)}. Now attacking a decoy.`;
  if (state.contradictions.length) return "Some stories do not match, but nobody has failed a test.";
  return state.round?.decided ? "Time is up. No one was caught lying." : "Every device's story matches its neighbours'.";
}

function Legend() {
  const looks: Look[] = ["disputed", "prime", "testing", "exonerated", "guilty"];
  return (
    <div className="legend">
      <span className="key"><svg width="26" height="8" aria-hidden="true">
        <line className="link disputed" x1="0" y1="4" x2="26" y2="4" /></svg>Contradiction</span>
      {looks.map((look) => <StatusTag key={look} look={look} />)}
      <span className="key odd"><EyeIcon />Unusual, not a verdict</span>
    </div>
  );
}
