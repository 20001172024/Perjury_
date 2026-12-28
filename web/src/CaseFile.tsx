import { useEffect, useState } from "react";
import {
  clockText, get, send, type CaseFileData, type TestResult, type Testimony,
} from "./api";
import { EyeIcon, lookOf, StatusTag } from "./status";

interface Props {
  device: string;
  clock: number; // refetch whenever the simulated clock moves
  onClose: () => void;
}

export function CaseFile({ device, clock, onClose }: Props) {
  const [file, setFile] = useState<CaseFileData | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    get<CaseFileData>(`device/${device}`)
      .then((data) => { if (current) { setFile(data); setProblem(null); } })
      .catch((e: Error) => { if (current) setProblem(e.message); });
    return () => { current = false; };
  }, [device, clock]);

  const ready = file?.id === device ? file : null;
  return (
    <section className="case-file" aria-label={`Case file: ${device}`}>
      <header>
        <div>
          <h2>{device}</h2>
          {ready && <p className="segment">{ready.segment}</p>}
        </div>
        <button className="quiet-button" onClick={onClose}>Back to record</button>
      </header>
      {problem && <p className="problem">Could not open this file. {problem}</p>}
      {!ready && !problem && <p className="empty">Opening the file…</p>}
      {ready && <Contents file={ready} />}
    </section>
  );
}

function Contents({ file }: { file: CaseFileData }) {
  return (
    <div className="scroll">
      <div className="finding">
        <StatusTag look={lookOf(file)} />
        <p>{explain(file)}</p>
        {file.status === "guilty" && (
          <button onClick={() => send(`release/${file.id}`)}>Release {file.id}</button>
        )}
      </div>
      {file.suspicious && (
        <div className="odd-note">
          <EyeIcon />
          <p><strong>Unusual behaviour, not a verdict.</strong> {sentence(file.suspicious)}.
            This label can only ask a person to look.</p>
        </div>
      )}
      {file.tests.length > 0 && (
        <>
          <h3>Test results</h3>
          <ul className="tests">
            {file.tests.map((t) => <Test key={`${t.kind}${t.peer}`} test={t} />)}
          </ul>
        </>
      )}
      <h3>Testimony, last {file.window} seconds</h3>
      {file.testimony.length === 0
        ? <p className="empty">{file.status === "guilty"
            ? "Its reports no longer count as evidence while it is in the decoy network."
            : "No connections reported in this period."}</p>
        : <TestimonyTable device={file.id} rows={file.testimony} />}
    </div>
  );
}

function explain(file: CaseFileData): string {
  if (file.testing === "bait")
    return "The controller is sending it test connections that copy the disputed ones. An honest device reports them.";
  if (file.testing === "silence")
    return "The disputed links are blocked for a moment. An honest device reports nothing on them.";
  if (file.reason) return file.reason;
  switch (file.status) {
    case "prime": return "Every smallest set of liars that explains the contradictions includes this device. It is tested before anyone acts.";
    case "disputed": return "Some smallest sets of liars include this device and others do not. A test will settle it.";
    case "cleared": return "It appears in a contradiction, but the simplest explanation blames the other end.";
    case "unresolved": return "This dispute is too tangled to solve exactly, so the device will be tested.";
    default: return "Its reports agree with what every neighbour says.";
  }
}

function sentence(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function Test({ test }: { test: TestResult }) {
  const finding = test.kind === "bait"
    ? `Reported ${test.trials - test.suspicious} of ${test.trials} test connections from ${test.peer} on port ${test.port}.`
    : `Claimed traffic with ${test.peer} in ${test.suspicious} of ${test.trials} moments while the link was blocked.`;
  return (
    <li className={test.failed ? "failed" : "passed"}>
      <strong>{test.kind === "bait" ? "Bait test" : "Silence test"}: {test.failed ? "failed" : "passed"}</strong>
      <span>{finding}</span>
    </li>
  );
}

function TestimonyTable({ device, rows }: { device: string; rows: Testimony[] }) {
  return (
    <table className="testimony">
      <thead>
        <tr><th>Neighbour</th><th>{device} says</th><th>Neighbour says</th></tr>
      </thead>
      {rows.map((row) => (
        <tbody key={row.peer} className={row.contradiction ? "conflict" : ""}>
          <tr>
            <th scope="row">{row.peer}{row.contradiction && <em>Contradiction</em>}</th>
            <td>{row.own}</td><td>{row.theirs}</td>
          </tr>
          {row.recent.map((r, i) => (
            <tr key={i} className="line">
              <th scope="row">{clockText(r.time)}, port {r.port}</th>
              <td>{r.own ? "Reported" : "Silent"}</td>
              <td>{r.theirs ? "Reported" : "Silent"}</td>
            </tr>
          ))}
        </tbody>
      ))}
    </table>
  );
}
