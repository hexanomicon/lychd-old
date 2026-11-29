import type { RunEventEnvelope } from "./models";

export type RunEventCursor = {
  lastSeq: number;
};

export type RunRefetchReason = "gap" | "resync";

export type RunEventDisposition = {
  cursor: RunEventCursor;
  action: "deliver" | "ignore" | RunRefetchReason;
};

export function initialRunEventCursor(lastSeq = -1): RunEventCursor {
  return { lastSeq };
}

/**
 * Admit only contiguous events, ignore replay duplicates, and gate every loss.
 *
 * An explicit `resync` marker establishes the server's replacement boundary.
 * A numeric gap is never applied speculatively: both cases require an
 * authoritative run snapshot before later events can be reduced.
 */
export function reduceRunEventCursor(
  cursor: RunEventCursor,
  event: RunEventEnvelope
): RunEventDisposition {
  if (event.kind === "resync") {
    return {
      cursor: { lastSeq: event.seq },
      action: "resync"
    };
  }
  if (event.seq <= cursor.lastSeq) {
    return { cursor, action: "ignore" };
  }
  if (event.seq !== cursor.lastSeq + 1) {
    return { cursor, action: "gap" };
  }
  return {
    cursor: { lastSeq: event.seq },
    action: "deliver"
  };
}
