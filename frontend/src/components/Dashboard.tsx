import ScoreList from "./ScoreList";
import type { AirportScore } from "../api/types";

interface Props {
  scores: Record<string, AirportScore> | null;
}

export default function Dashboard({ scores }: Props) {
  return (
    <aside className="dashboard">
      <div className="dashboard__header">Investment Scores</div>
      {scores
        ? <ScoreList scores={scores} />
        : <p className="dashboard__empty">No analysis yet for this session.</p>
      }
    </aside>
  );
}
