import { useState } from "react";
import { clockText, send, type DecoyCell } from "./api";
import { DeviceGlyph } from "./DeviceGlyph";
import { useSize } from "./useSize";

/** The fake network, drawn from the attacker's point of view: it thinks it is winning. */
export function DecoyView({ cells, clock }: { cells: DecoyCell[]; clock: number }) {
  const [chosen, setChosen] = useState(cells[0].device);
  const cell = cells.find((c) => c.device === chosen) ?? cells[0];
  const breached = cell.copies.filter((c) => c.hits > 0).length;
  const idle = cell.steps === 0 && clock - cell.since > 60;
  return (
    <section className="decoy" aria-label="Decoy network">
      <header>
        <h2>Decoy network</h2>
        {cells.length > 1 && (
          <div className="tabs" role="group" aria-label="Devices held">
            {cells.map((c) => (
              <button key={c.device} aria-pressed={c.device === cell.device}
                onClick={() => setChosen(c.device)}>{c.device}</button>
            ))}
          </div>
        )}
      </header>
      <FakeNetwork cell={cell} />
      {idle ? (
        <p className="decoy-story">
          <strong>No attack seen in here.</strong> {cell.device} may be innocent. Read its case
          file and consider releasing it.
        </p>
      ) : (
        <dl className="two-stories">
          <div>
            <dt>What {cell.device} believes</dt>
            <dd>{breached} {breached === 1 ? "device" : "devices"} breached</dd>
          </div>
          <div>
            <dt>What really happened</dt>
            <dd>{cell.leaked} real {cell.leaked === 1 ? "device" : "devices"} reached since {clockText(cell.since)}</dd>
          </div>
        </dl>
      )}
      <footer>
        <span>{cell.steps} attack steps absorbed.
          {cell.protected.length > 0 && ` Would also have hit ${cell.protected.length} more real ${
            cell.protected.length === 1 ? "device" : "devices"}.`}</span>
        <button onClick={() => send(`release/${cell.device}`)}>Release {cell.device}</button>
      </footer>
    </section>
  );
}

function FakeNetwork({ cell }: { cell: DecoyCell }) {
  const { ref, width, height } = useSize<HTMLDivElement>();
  const centre = { x: width / 2, y: height / 2 - 6 };
  const reach = { x: width / 2 - 48, y: height / 2 - 40 };
  return (
    <div className="fake" ref={ref}>
      {width > 0 && (
        <svg width={width} height={height} role="img"
          aria-label={`${cell.device} attacking copies of its neighbours`}>
          {cell.copies.map((copy, i) => {
            const angle = (i / cell.copies.length) * Math.PI * 2 - Math.PI / 2;
            const x = centre.x + Math.cos(angle) * reach.x;
            const y = centre.y + Math.sin(angle) * reach.y;
            const hit = copy.hits > 0;
            return (
              <g key={copy.id} className={hit ? "copy breached" : "copy"}>
                <line x1={centre.x} y1={centre.y} x2={x} y2={y} />
                <g transform={`translate(${x} ${y})`}>
                  <circle r="14" />
                  <DeviceGlyph id={copy.id} />
                  <text y="27">{copy.id}</text>
                  {hit && <text className="hits" y="40">{copy.hits} hits</text>}
                </g>
              </g>
            );
          })}
          <g className="prisoner" transform={`translate(${centre.x} ${centre.y})`}>
            <circle r="18" />
            <DeviceGlyph id={cell.device} />
            <text y="33">{cell.device}</text>
          </g>
        </svg>
      )}
    </div>
  );
}
