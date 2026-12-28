// Fixed positions for the map. Devices are grouped by segment and then stay put:
// a map that keeps moving would compete with the evidence for attention.
import {
  forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY,
  type SimulationNodeDatum,
} from "d3-force";
import type { Device } from "./api";

export interface Point { x: number; y: number }
interface Node extends SimulationNodeDatum { id: string; segment: string }

export const ANCHORS: Record<string, Point> = {
  "Staff laptops": { x: 0.2, y: 0.36 },
  Servers: { x: 0.52, y: 0.42 },
  Lab: { x: 0.83, y: 0.36 },
  IoT: { x: 0.52, y: 0.86 },
};

const PADDING = { side: 46, top: 40, bottom: 46 };

export function placeDevices(
  devices: Device[], links: [string, string][], width: number, height: number,
): Map<string, Point> {
  const nodes: Node[] = devices.map((d, i) => ({
    id: d.id,
    segment: d.segment,
    // Deterministic start, so the same case always draws the same map.
    x: ANCHORS[d.segment].x * width + Math.cos(i * 2.4) * 40,
    y: ANCHORS[d.segment].y * height + Math.sin(i * 2.4) * 40,
  }));
  const room = Math.min(50, Math.sqrt((width * height) / devices.length) * 0.36);
  const known = new Set(devices.map((d) => d.id));
  const edges = links
    .filter(([a, b]) => known.has(a) && known.has(b))
    .map(([source, target]) => ({ source, target }));
  const simulation = forceSimulation(nodes)
    .force("x", forceX<Node>((n) => ANCHORS[n.segment].x * width).strength(0.22))
    .force("y", forceY<Node>((n) => ANCHORS[n.segment].y * height).strength(0.2))
    .force("push", forceManyBody().strength(-60))
    .force("space", forceCollide(room).strength(1).iterations(3))
    .force("link", forceLink<Node, { source: string; target: string }>(edges)
      .id((n) => n.id).strength(0.01))
    .stop();
  for (let i = 0; i < 300; i++) {
    simulation.tick();
    for (const n of nodes) {
      n.x = clamp(n.x!, PADDING.side, width - PADDING.side);
      n.y = clamp(n.y!, PADDING.top, height - PADDING.bottom);
    }
  }
  return new Map(nodes.map((n) => [n.id, { x: n.x!, y: n.y! }]));
}

function clamp(value: number, low: number, high: number): number {
  return Math.max(low, Math.min(high, value));
}
