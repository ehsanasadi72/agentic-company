import type { ConversationTurn } from './api';

export function responseRequestStatus(turn: Pick<ConversationTurn, 'state' | 'response_available' | 'run_id' | 'blocked_reason'>): string {
  if (turn.state === 'blocked' && turn.blocked_reason === 'RUN_PAUSED')
    return 'Run paused at a safe boundary. Its recorded work and usage are preserved.';
  if (turn.state === 'blocked' && turn.blocked_reason === 'RUN_CANCELLED')
    return 'Run cancelled at a safe boundary. Its recorded work and usage are preserved.';
  if (turn.state === 'blocked' && turn.blocked_reason === 'RESUME_REVIEW_REQUIRED')
    return 'The paused boundary changed. Review the current model, source and tool permissions before starting a new request.';
  if (turn.state === 'blocked' && !turn.run_id && turn.blocked_reason === 'MODEL_EXECUTION_UNAVAILABLE')
    return 'Review the model setup before starting.';
  if (turn.state === 'unknown' && turn.blocked_reason === 'USAGE_EXCEEDS_BOUND')
    return 'The model reported usage above the confirmed limit. The reservation needs review.';
  return conversationTurnStatus(turn.state, turn.response_available);
}

export function conversationTurnStatus(state: string, responseAvailable: boolean): string {
  if (state === 'blocked') return 'Response request blocked.';
  if (state === 'queued') return 'Response request queued.';
  if (state === 'unknown') return 'Outcome unknown. Check the run before requesting another response.';
  if (state === 'completed') return responseAvailable ? 'Response complete.' : 'Run completed, but the response is unavailable.';
  return 'Check the status of this response request.';
}
