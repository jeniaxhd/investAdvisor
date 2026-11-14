// Wire contract: shared/contracts.py and docs/contracts.md.
export const roles = ["demand", "location", "economics", "budget"] as const;
export type Role = (typeof roles)[number];
export type Mode = "live" | "saved_demo";
export type Availability = "ok" | "unavailable";
export type Verdict = "positive" | "mixed" | "negative" | "unknown";
export type Outcome = "SUPPORT" | "MODIFY" | "REJECT" | "INSUFFICIENT_EVIDENCE";
export type Proposal = {
  description: string;
  location: string;
  estimated_cost: number | null;
  available_budget: number | null;
  currency: string;
  goals?: string[];
};
export type Source = { id: string; title: string; url?: string | null };
export type ContextNote = {
  text: string;
  kind: "observed" | "assumed" | "synthetic";
  source_ids: string[];
};
export type SimilarProject = ContextNote & {
  title: string;
  location: string;
  amount: number | null;
  amount_type: "total_cost" | "grant" | "unknown";
  currency: string | null;
};
export type PreparedContext = {
  region_summary: ContextNote;
  demand_notes: ContextNote[];
  location_environment_notes: ContextNote[];
  cost_notes: ContextNote[];
  funding_notes: ContextNote[];
  similar_projects: SimilarProject[];
  sources: Source[];
};
export type AnalystResult = {
  role: Role;
  score?: number | null;
  score_reason?: string | null;
  availability: Availability;
  error: string | null;
  summary: string;
  verdict: Verdict;
  key_points: string[];
  assumptions: string[];
  missing_data: string[];
  source_ids: string[];
};
export type JudgeReview = {
  availability: Availability;
  error: string | null;
  status: "PASS" | "WARN" | "INSUFFICIENT_EVIDENCE";
  project_outcome: Outcome;
  issues: {
    role: Role | "all";
    severity: "warning" | "error";
    message: string;
  }[];
  summary: string;
  limitations: string[];
};
export type Recommendation = {
  outcome: Outcome;
  score?: number | null;
  score_reason?: string | null;
  rationale: string[];
  changes_or_next_steps: string[];
  limitations: string[];
  improvements?: {
    title: string;
    rationale: string;
    tradeoff: string;
    cost_line_index: number | null;
    proposed_quantity: number | null;
    proposed_unit_cost: number | null;
    cost_basis: string;
    source_ids: string[];
  }[];
};
export type Report = {
  proposal: Proposal;
  cost_estimate?: {
    estimated_cost: number | null;
    low: number | null;
    high: number | null;
    currency: string;
    basis: string;
    breakdown: { label: string; quantity: number; unit: string; unit_cost: number; total: number }[];
    assumptions: string[];
    missing_data: string[];
    source_ids: string[];
  };
  context: PreparedContext;
  results: AnalystResult[];
  judge_review: JudgeReview;
  recommendation: Recommendation;
  budget_figures: {
    estimated_cost: number | null;
    available_budget: number | null;
    budget_gap: number | null;
    currency: string;
  };
  mode: Mode;
  analysis_rounds: number;
};
