/**
 * Message of a caught error: its own message for an Error, the value written as text for anything else thrown.
 */
export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
