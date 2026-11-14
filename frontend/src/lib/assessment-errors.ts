const configurationMessage = "Claude configuration is invalid. Check ANTHROPIC_API_KEY, INVESTADVISOR_MODEL, LLM_PROVIDER and LLM_TIMEOUT in backend/.env, then restart the backend. If the key is not scoped to a workspace, also check ANTHROPIC_WORKSPACE_ID.";
const upstreamConfigurationMessage = "Konfigurácia LLM nie je platná. Skontrolujte nastavenia backendu.";

export class AssessmentServiceError extends Error {
  readonly status: number;
  readonly retryable: boolean;
  constructor(message: string, status: number, retryable: boolean) {
    super(message);
    this.status = status;
    this.retryable = retryable;
    this.name = "AssessmentServiceError";
  }
}

export function presentAssessmentError(message: string): string {
  return message.replace(upstreamConfigurationMessage, configurationMessage);
}

export function assessmentServiceError(status: number, detail?: string): AssessmentServiceError {
  const configuration = detail?.includes(upstreamConfigurationMessage) || detail?.includes("Claude configuration is invalid.") || detail?.includes("LLM configuration is invalid.");
  const retryable = !configuration && (status === 429 || status >= 500);
  const message = presentAssessmentError(detail?.trim() || `The assessment service returned HTTP ${status}.`);
  return new AssessmentServiceError(`${message} (HTTP ${status})`, status, retryable);
}