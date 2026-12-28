// Small line drawings so a device's role is readable without its name.
const PATHS: Record<string, string> = {
  Laptop: "M-6-5H6V3H-6ZM-9 6H9",
  Server: "M-6-7H6V-1H-6ZM-6 1H6V7H-6ZM-3-4h.1M-3 4h.1",
  Lab: "M-2.5-7H2.5M-1.5-7V-2L-6 6H6L1.5-2V-7M-3.8 2H3.8",
  Camera: "M-7-4H3V4H-7ZM3-1 7-4V4L3 1",
  Sensor: "M0-1v.1M-3 3a4.6 4.6 0 0 1 0-8M3 3a4.6 4.6 0 0 0 0-8M-6 5.5a8.6 8.6 0 0 1 0-13M6 5.5a8.6 8.6 0 0 0 0-13",
};

export function DeviceGlyph({ id }: { id: string }) {
  return <path className="glyph" d={PATHS[id.split("-")[0]]} />;
}
