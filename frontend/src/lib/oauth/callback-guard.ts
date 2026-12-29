/**
 * Idempotency guard for React StrictMode double-invocation on OAuth callbacks.
 * Ensures a given (code, state) pair is only exchanged once per mount lifecycle
 * while allowing legitimate retries when new callback parameters arrive.
 */
export function claimOAuthCallbackAttempt(
  attemptedRef: { current: string | null },
  code: string,
  state: string
): boolean {
  const key = `${code}:${state}`;
  if (attemptedRef.current === key) {
    return false;
  }
  attemptedRef.current = key;
  return true;
}
