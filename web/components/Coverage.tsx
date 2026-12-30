import type { Match } from "@/lib/match";

/** One square per tool the role asks for: filled when you have it. */
export function Coverage({ match }: { match: Match }) {
  const { asks, have, sorted } = match;
  if (!asks.length) return <p className="cover none">{sorted ? "No tool is a must-have" : "Names no tools"}</p>;
  return (
    <p className="cover">
      <span className="squares" aria-hidden>
        {asks.map((s, i) => <i key={s} className={i < have.length ? "on" : ""} />)}
      </span>
      <span><b>{have.length} of {asks.length}</b> {sorted ? "must-haves" : "tools it names"}</span>
    </p>
  );
}
