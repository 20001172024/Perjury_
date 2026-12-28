import { Fragment, useEffect, useRef } from "react";
import { clockText, type CourtEvent } from "./api";

interface Props {
  events: CourtEvent[];
  onSelect: (device: string) => void;
}

/** The transcript. Follows new lines unless the reader has scrolled up. */
export function CourtRecord({ events, onSelect }: Props) {
  const list = useRef<HTMLOListElement>(null);
  const following = useRef(true);
  const latest = events.at(-1)?.id;

  useEffect(() => {
    if (following.current) list.current?.scrollTo({ top: list.current.scrollHeight });
  }, [latest]);

  return (
    <section className="record" aria-label="Court record">
      <h2>Court record</h2>
      {events.length === 0 ? (
        <p className="empty">
          Nothing to record. For every connection so far, both ends tell the same story.
          Run a case to see what happens when one of them lies.
        </p>
      ) : (
        <ol ref={list} aria-live="polite" onScroll={(e) => {
          const box = e.currentTarget;
          following.current = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
        }}>
          {events.map((event) => (
            <li key={event.id} className={`entry kind-${event.kind}`}>
              <time>{clockText(event.time)}</time>
              <p><LinkedText event={event} onSelect={onSelect} /></p>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

/** Turns device names in a sentence into buttons that open their case files. */
function LinkedText({ event, onSelect }: { event: CourtEvent; onSelect: (d: string) => void }) {
  const parts = event.text.split(/((?:Laptop|Server|Lab|Camera|Sensor)-\d+)/);
  return parts.map((part, i) =>
    i % 2 ? (
      <button key={i} className="name-link" onClick={() => onSelect(part)}>{part}</button>
    ) : (
      <Fragment key={i}>{part}</Fragment>
    ),
  );
}
