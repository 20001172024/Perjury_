import { useMemo } from "react";
import type { Device, Snapshot } from "./api";
import { DeviceGlyph } from "./DeviceGlyph";
import { ANCHORS, placeDevices, type Point } from "./layout";
import { LABEL, lookOf, Mark } from "./status";
import { useSize } from "./useSize";

interface Props {
  state: Snapshot;
  selected: string | null;
  onSelect: (device: string) => void;
}

export function NetworkMap({ state, selected, onSelect }: Props) {
  const { ref, width, height } = useSize<HTMLDivElement>();
  // Positions depend on the case and the window, not on live traffic.
  const places = useMemo(
    () => (width ? placeDevices(state.devices, state.links, width, height) : null),
    [width, height, state.seed],
  );
  return (
    <div className="map" ref={ref}>
      {places && (
        <svg width={width} height={height} role="group" aria-label="Network map">
          <Links state={state} places={places} />
          <SegmentNames devices={state.devices} places={places} />
          {state.devices.map((d) => (
            <DeviceNode key={d.id} device={d} at={places.get(d.id)!}
              selected={d.id === selected} onSelect={onSelect} />
          ))}
        </svg>
      )}
    </div>
  );
}

function SegmentNames({ devices, places }: { devices: Device[]; places: Map<string, Point> }) {
  return (
    <g className="segment-names">
      {Object.keys(ANCHORS).map((segment) => {
        const points = devices.filter((d) => d.segment === segment).map((d) => places.get(d.id)!);
        const x = points.reduce((sum, p) => sum + p.x, 0) / points.length;
        const y = Math.min(...points.map((p) => p.y)) - 26;
        return <text key={segment} x={x} y={y}>{segment}</text>;
      })}
    </g>
  );
}

function Links({ state, places }: { state: Snapshot; places: Map<string, Point> }) {
  const disputed = new Set(state.contradictions.map((c) => `${c.a}|${c.b}`));
  return (
    <g>
      {state.links.filter(([a, b]) => !disputed.has(`${a}|${b}`)).map(([a, b]) => (
        <Line key={`${a}|${b}`} from={places.get(a)!} to={places.get(b)!} className="link" />
      ))}
      {state.contradictions.map((c) => (
        <Line key={`${c.a}|${c.b}`} from={places.get(c.a)!} to={places.get(c.b)!}
          className="link disputed"
          title={`${c.a} and ${c.b} disagree about ${c.mismatched} of ${c.total} connections`} />
      ))}
      {state.blocked.map(([a, b]) => {
        const p = places.get(a)!, q = places.get(b)!;
        return (
          <g key={`${a}|${b}`} className="roadblock"
            transform={`translate(${(p.x + q.x) / 2} ${(p.y + q.y) / 2})`}>
            <title>{`Link blocked to test ${a}`}</title>
            <circle r="9" /><path d="M-5 0H5" />
          </g>
        );
      })}
    </g>
  );
}

function Line({ from, to, className, title }:
  { from: Point; to: Point; className: string; title?: string }) {
  return (
    <line className={className} x1={from.x} y1={from.y} x2={to.x} y2={to.y}>
      {title && <title>{title}</title>}
    </line>
  );
}

function DeviceNode({ device, at, selected, onSelect }:
  { device: Device; at: Point; selected: boolean; onSelect: (id: string) => void }) {
  const look = lookOf(device);
  const loud = look !== "quiet" && look !== "cleared"; // only label what needs attention
  const words = LABEL[look] + (device.suspicious ? ", unusual behaviour" : "");
  return (
    <g className={`device look-${look} ${selected ? "selected" : ""}`}
      transform={`translate(${at.x} ${at.y})`} role="button" tabIndex={0}
      aria-label={`${device.id}: ${words}. Open case file.`}
      onClick={() => onSelect(device.id)}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onSelect(device.id);
        }
      }}>
      <circle className="hit" r="30" />
      {device.suspicious && <circle className="odd-ring" r="22" />}
      {device.testing && <circle className="test-ring" r="20" />}
      <circle className="body" r="16" />
      <DeviceGlyph id={device.id} />
      {loud && <g transform="translate(13 -13)"><Mark look={look} /></g>}
      <text className="name" y="30">{device.id}</text>
      {loud && <text className="verdict" y="44">{LABEL[look]}</text>}
    </g>
  );
}
