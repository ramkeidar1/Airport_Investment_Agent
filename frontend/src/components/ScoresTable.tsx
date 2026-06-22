import type { AirportScore } from "../api/types";

interface Props {
  scores: Record<string, AirportScore>;
}

function fmt(value: number | null): string {
  return value === null ? "—" : value.toFixed(1);
}

export default function ScoresTable({ scores }: Props) {
  const rows = Object.entries(scores).sort(
    ([, a], [, b]) => b.display_score - a.display_score
  );

  return (
    <div className="scores-table-wrapper">
      <table className="scores-table">
        <thead>
          <tr>
            <th>Airport</th>
            <th>Score</th>
            <th>Utilization</th>
            <th>Growth</th>
            <th>Delay Score</th>
            <th>Long-haul</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([iata, s]) => (
            <tr key={iata}>
              <td className="scores-table__airport">
                {iata}
                {s.partial && <span className="scores-table__partial" title={`Missing: ${s.missing_sources.join(", ")}`}>⚠</span>}
              </td>
              <td className="scores-table__score">{s.display_score.toFixed(1)}</td>
              <td>{fmt(s.sub_scores.utilization)}</td>
              <td>{fmt(s.sub_scores.growth)}</td>
              <td>{fmt(s.sub_scores.delay)}</td>
              <td>{fmt(s.sub_scores.long_haul)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
