import { useEffect, useState } from "react";
import type { AirportScore } from "../api/types";

interface Props {
  iata: string;
  score: AirportScore;
  rank: number;
  total: number;
}

const SUB_SCORE_META = [
  { key: "utilization" as const, label: "Utilzn" },
  { key: "growth"      as const, label: "Growth" },
  { key: "delay"       as const, label: "Delay"  },
  { key: "long_haul"   as const, label: "L-Haul" },
];

function scoreTier(v: number, max: 10 | 100): "strong" | "moderate" | "weak" {
  const pct = max === 10 ? v * 10 : v;
  if (pct >= 70) return "strong";
  if (pct >= 45) return "moderate";
  return "weak";
}

function confidenceTier(missingSources: string[]): {
  label: "HIGH" | "MEDIUM" | "LOW";
  tier: "strong" | "moderate" | "weak";
} {
  const pct = Math.round(((4 - missingSources.length) / 4) * 100);
  if (pct === 100) return { label: "HIGH",   tier: "strong"   };
  if (pct >= 50)   return { label: "MEDIUM", tier: "moderate" };
  return             { label: "LOW",    tier: "weak"     };
}

function truncateSources(sources: string[]): string {
  if (sources.length <= 2) return sources.join(", ");
  return `${sources.slice(0, 2).join(", ")} +${sources.length - 2} more`;
}

export default function ScoreCard({ iata, score, rank, total }: Props) {
  const [mounted, setMounted] = useState(false);
  useEffect(() => { setMounted(true); }, []);

  const tier = scoreTier(score.display_score, 10);
  const conf = confidenceTier(score.missing_sources);

  return (
    <article className={`score-card${score.partial ? " score-card--partial" : ""}`}>
      <div className="score-card__header">
        <div className="score-card__identity">
          <div className="score-card__iata">{iata}</div>
          <div className="score-card__rank">#{rank} of {total}</div>
        </div>
        <div className="score-card__right">
          <div className={`score-card__badge score-card__badge--${tier}`}>
            {score.display_score.toFixed(1)}
          </div>
          <div className={`score-card__confidence score-card__confidence--${conf.tier}`}>
            {conf.label}
          </div>
        </div>
      </div>

      <div className="score-card__subs">
        {SUB_SCORE_META.map(({ key, label }) => {
          const raw = score.sub_scores[key];
          const isNull = raw === null;
          const pct = isNull ? 0 : raw;
          const subTier = isNull ? "null" : scoreTier(raw, 100);
          return (
            <div key={key} className="score-card__sub-row">
              <span className={`score-card__sub-label${isNull ? " score-card__sub-label--missing" : ""}`}>
                {label}
              </span>
              <div className="score-card__bar-track">
                <div
                  className={`score-card__bar-fill score-card__bar-fill--${subTier}`}
                  style={{ width: mounted && !isNull ? `${pct}%` : "0%" }}
                />
              </div>
              <span className={`score-card__sub-value${isNull ? " score-card__sub-value--null" : ""}`}>
                {isNull ? "—" : raw.toFixed(0)}
              </span>
            </div>
          );
        })}
      </div>

      {score.partial && (
        <div className="score-card__partial-strip">
          ⚠ Partial · <code>{truncateSources(score.missing_sources)}</code>
        </div>
      )}
    </article>
  );
}
