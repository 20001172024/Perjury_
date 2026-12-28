// One place for how each verdict looks: always a symbol and words, never colour alone.
import type { Device, Status } from "./api";

export type Look = Status | "testing";

export const LABEL: Record<Look, string> = {
  quiet: "No disputes",
  cleared: "Cleared for now",
  disputed: "Disputed",
  prime: "Prime suspect",
  testing: "Under test",
  unresolved: "Unresolved",
  exonerated: "Exonerated",
  guilty: "Guilty",
};

const SYMBOL: Record<Look, string> = {
  quiet: "",
  cleared: "M-3.5 0H3.5",
  disputed: "M-2.4 -2.2a2.5 2.3 0 1 1 3.4 2.1q-1 .5-1 1.6M0 4.1v.1",
  prime: "M0-4.2V1M0 4v.1",
  testing: "M-1.2 1.2A3 3 0 1 1 .9.6M1 1 4 4",
  unresolved: "M-3.6-1.4H3.6M-3.6 1.6H3.6M1.8-4-1.8 4",
  exonerated: "M-3.7.2-1 3 3.8-2.8",
  guilty: "M-3-3 3 3M3-3-3 3",
};

export function lookOf(device: Device): Look {
  return device.testing ? "testing" : device.status;
}

/** Drawn around (0, 0) so it works inside the map as well as in text. */
export function Mark({ look, radius = 8 }: { look: Look; radius?: number }) {
  return (
    <g className={`mark look-${look}`}>
      <circle r={radius} />
      <path d={SYMBOL[look]} transform={`scale(${radius / 8})`} />
    </g>
  );
}

export function StatusTag({ look }: { look: Look }) {
  return (
    <span className={`status-tag look-${look}`}>
      <svg width="18" height="18" viewBox="-9 -9 18 18" aria-hidden="true">
        <Mark look={look} />
      </svg>
      {LABEL[look]}
    </span>
  );
}

export function EyeIcon() {
  return (
    <svg className="eye" width="18" height="14" viewBox="-9 -7 18 14" aria-hidden="true">
      <path d="M-8 0Q0-9 8 0 0 9-8 0Z" />
      <circle r="2.3" />
    </svg>
  );
}
