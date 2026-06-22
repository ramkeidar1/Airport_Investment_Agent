import type { AirportScore } from "../api/types";
import ScoreCard from "./ScoreCard";

interface Props {
  scores: Record<string, AirportScore>;
}

export default function ScoreList({ scores }: Props) {
  const sorted = Object.entries(scores).sort(
    ([, a], [, b]) => b.display_score - a.display_score
  );

  return (
    <div className="score-list">
      {sorted.map(([iata, score], i) => (
        <ScoreCard
          key={iata}
          iata={iata}
          score={score}
          rank={i + 1}
          total={sorted.length}
        />
      ))}
    </div>
  );
}
