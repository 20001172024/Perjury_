// Types mirror api/session.py. The server decides what may be shown, so the
// interface never holds a secret it has to hide.
import { useEffect, useRef, useState } from "react";

export type Status =
  | "quiet" | "cleared" | "disputed" | "prime" | "unresolved" | "exonerated" | "guilty";

export interface Device {
  id: string;
  segment: string;
  status: Status;
  testing: "bait" | "silence" | null;
  suspicious: string | null;
}
export interface CourtEvent {
  id: number;
  time: number;
  kind: string;
  devices: string[];
  text: string;
}
export interface DecoyCell {
  device: string;
  reason: string;
  since: number;
  steps: number;
  protected: string[];
  leaked: number;
  copies: { id: string; hits: number }[];
}
export interface Round {
  secret: boolean;
  elapsed: number;
  limit: number;
  decided: boolean;
  revealed: boolean;
  scenario?: string;
  summary?: string;
  hacked?: string[];
  framed?: string[];
  caught?: string[];
  missed?: string[];
  wronged?: string[];
  suspicious?: string[];
}
export interface Snapshot {
  clock: number;
  running: boolean;
  speed: number;
  seed: number;
  loss: number;
  awareness: number;
  devices: Device[];
  links: [string, string][];
  contradictions: { a: string; b: string; mismatched: number; total: number }[];
  blocked: [string, string][];
  events: CourtEvent[];
  decoy: DecoyCell[];
  round: Round | null;
}
export interface Testimony {
  peer: string;
  own: number;
  theirs: number;
  agreed: number;
  contradiction: boolean;
  recent: { time: number; port: number; own: boolean; theirs: boolean }[];
}
export interface TestResult {
  kind: "bait" | "silence";
  peer: string;
  port: number;
  trials: number;
  suspicious: number;
  failed: boolean;
}
export interface CaseFileData extends Device {
  window: number;
  reason: string;
  testimony: Testimony[];
  tests: TestResult[];
}
export interface Attack {
  id: string;
  title: string;
  summary: string;
  attackers: number;
}
export interface Options {
  devices: { id: string; segment: string }[];
  attacks: Attack[];
  speeds: number[];
}
export interface ResultRow {
  sweep: string;
  value: string;
  method: string;
  [column: string]: string;
}
export interface Results {
  meta: { command: string; seeds: [number, number]; runs_per_setting: number } | null;
  rows: ResultRow[];
}

export async function get<T>(path: string): Promise<T> {
  const reply = await fetch(`/api/${path}`);
  if (!reply.ok) throw new Error(await explain(reply));
  return reply.json();
}

export async function send(path: string, body: object = {}): Promise<void> {
  const reply = await fetch(`/api/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!reply.ok) throw new Error(await explain(reply));
}

async function explain(reply: Response): Promise<string> {
  const body = await reply.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : `The server refused (${reply.status}).`;
}

/** Live picture of the case. Keeps the last picture on screen while reconnecting. */
export function useSnapshot(): { state: Snapshot | null; connected: boolean } {
  const [state, setState] = useState<Snapshot | null>(null);
  const [connected, setConnected] = useState(true);
  const retry = useRef<number>(undefined);

  useEffect(() => {
    let socket: WebSocket;
    let stopped = false;
    const open = () => {
      const scheme = location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${scheme}://${location.host}/ws`);
      socket.onopen = () => setConnected(true);
      socket.onmessage = (message) => setState(JSON.parse(message.data));
      socket.onclose = () => {
        if (stopped) return;
        setConnected(false);
        retry.current = window.setTimeout(open, 1000);
      };
    };
    open();
    return () => {
      stopped = true;
      clearTimeout(retry.current);
      socket.close();
    };
  }, []);
  return { state, connected };
}

export function clockText(seconds: number): string {
  const whole = Math.floor(seconds);
  return `${String(Math.floor(whole / 60)).padStart(2, "0")}:${String(whole % 60).padStart(2, "0")}`;
}
