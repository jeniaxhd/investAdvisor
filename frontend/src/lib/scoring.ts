import type { Report } from "./types";

export function assessmentScore(report: Report): number | null {
  // A categorical verdict is not a numeric assessment. Legacy reports have no score.
  return report.judge_review.availability === "ok"
    ? report.recommendation.score ?? null
    : null;
}
