import { useCallback, useEffect, useRef, useState } from "react";
import { DraftCommitter } from "@/domain/draftCommitter";

export interface DraftValue<Value> {
  readonly value: Value | null;
  readonly isDraft: boolean;
  readonly change: (value: Value) => void;
  /** Sends a change still waiting, resolving once the server has answered. */
  readonly flush: () => Promise<void>;
}

interface DraftValueOptions<Value> {
  /** What the value belongs to; a draft does not outlive it. */
  readonly scope: string;
  /** Time without a further change after which a change is sent. */
  readonly delayMilliseconds?: number;
  /** Sends a change, given what the server last took, and tells whether the server took it. */
  readonly onCommit: (value: Value, known: Value | null) => Promise<boolean>;
}

/**
 * Shows a value as the user changes it, until the server shows the change as its own.
 */
export function useDraftValue<Value>(
  committed: Value | null,
  { scope, delayMilliseconds = 0, onCommit }: DraftValueOptions<Value>,
): DraftValue<Value> {
  const [draft, setDraft] = useState<Value | null>(null);
  const [draftScope, setDraftScope] = useState(scope);
  const latestCommit = useRef(onCommit);
  const committer = useRef<DraftCommitter<Value> | null>(null);

  useEffect(() => {
    latestCommit.current = onCommit;
  }, [onCommit]);

  const committerOf = useCallback(() => {
    committer.current ??= new DraftCommitter<Value>({
      delayMilliseconds,
      commit: (value, known) => latestCommit.current(value, known),
      onDraftChanged: (next) => setDraft(() => next),
    });
    return committer.current;
  }, [delayMilliseconds]);

  if (draftScope !== scope) {
    setDraftScope(scope);
    setDraft(null);
  }
  useEffect(() => () => committerOf().discard(), [committerOf, scope]);
  useEffect(() => committerOf().observe(committed), [committerOf, committed]);

  const change = useCallback(
    (value: Value) => committerOf().change(value),
    [committerOf],
  );
  const flush = useCallback(() => committerOf().flush(), [committerOf]);
  const shown = draftScope === scope ? draft : null;
  return { value: shown ?? committed, isDraft: shown !== null, change, flush };
}
