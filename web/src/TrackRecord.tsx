import { useEffect, useState } from "react";
import { get, type ResultRow, type Results } from "./api";
import { Dialog } from "./Dialog";

const METHODS: Record<string, string> = {
  perjury: "Perjury",
  "no interrogation": "Perjury without tests",
  "most contradictions": "Blame the most contradicted",
  "any mismatch": "Blame anyone with a mismatch",
};
const TABLES: [string, string, string, Record<string, string>?][] = [
  ["behaviour", "What the attacker does", "Two attackers, 1% lost logs"],
  ["frame_up", "Frame-ups: hacked devices accusing one innocent device", "1% lost logs"],
  ["lie_share", "Careful attackers: share of attack traffic they lie about", "Two attackers"],
  ["awareness", "Chance the attacker recognises a test", "Two attackers"],
];

/** Every number here is read from the benchmark's own output file. */
export function TrackRecord({ onClose }: { onClose: () => void }) {
  const [results, setResults] = useState<Results | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => { get<Results>("results").then(setResults, () => setFailed(true)); }, []);
  return (
    <Dialog title="How well does it work?" onClose={onClose} wide>
      {failed && <p className="problem">Could not load the results. Is the server running?</p>}
      {!results && !failed && <p className="empty">Loading results…</p>}
      {results && !results.meta && (
        <p className="empty">No benchmark results yet. Run python -m eval.benchmark.</p>
      )}
      {results?.meta && (
        <div className="scroll">
          <p>{results.meta.runs_per_setting} simulated runs per line, test seeds{" "}
            {results.meta.seeds[0]} to {results.meta.seeds[1]}, never used for tuning. Caught is the
            share of hacked devices convicted. False is innocent devices convicted per run.</p>
          {TABLES.map(([sweep, title, note]) => (
            <ResultTable key={sweep} title={title} note={note}
              rows={results.rows.filter((r) => r.sweep === sweep)} percent={sweep !== "behaviour" && sweep !== "frame_up"}
              scale={sweep === "awareness" ? 100 : 1} />
          ))}
        </div>
      )}
    </Dialog>
  );
}

function ResultTable({ title, note, rows, percent, scale }:
  { title: string; note: string; rows: ResultRow[]; percent: boolean; scale: number }) {
  const values = [...new Set(rows.map((r) => r.value))];
  const cell = (value: string, method: string) =>
    rows.find((r) => r.value === value && r.method === method);
  return (
    <table className="results">
      <caption>{title} <span>{note}</span></caption>
      <thead>
        <tr>
          <th rowSpan={2} />
          {Object.values(METHODS).map((m) => <th key={m} colSpan={2}>{m}</th>)}
        </tr>
        <tr>{Object.keys(METHODS).flatMap((m) => [
          <th key={m + "c"}>Caught</th>, <th key={m + "f"}>False</th>])}</tr>
      </thead>
      <tbody>
        {values.map((value) => (
          <tr key={value}>
            <th scope="row">{percent ? `${Number(value) * scale}%` : value}</th>
            {Object.keys(METHODS).flatMap((m) => {
              const row = cell(value, m);
              return [
                <td key={m + "c"}>{row ? `${(Number(row.recall) * 100).toFixed(0)}%` : ""}</td>,
                <td key={m + "f"}>{row ? Number(row.false_per_run).toFixed(2) : ""}</td>,
              ];
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
