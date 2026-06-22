export interface Session {
  thread_id: string;
  name: string;
}

export interface SubScores {
  utilization: number | null;
  growth: number | null;
  delay: number | null;
  long_haul: number | null;
}

export interface AirportScore {
  sub_scores: SubScores;
  display_score: number;
  total: number;
  partial: boolean;
  missing_sources: string[];
}

export interface SSEEvent {
  thread_id: string;
  type: "token" | "done" | "error" | "scores";
  text?: string;
  data?: Record<string, AirportScore>;
}
