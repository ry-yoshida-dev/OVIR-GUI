/** Names the place of a value that did not match, e.g. `pictures[3].findings[0].confidence`. */
export interface GuardTrace {
  path: string;
}

/**
 * Tells whether a value from outside has the type T, noting in the trace where it does not.
 */
export type Guard<T> = (value: unknown, trace?: GuardTrace) => value is T;

export type FieldGuards<T> = { readonly [Key in keyof T]-?: Guard<T[Key]> };

export class UnexpectedDataError extends Error {}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export const isString = (value: unknown): value is string =>
  typeof value === "string";
export const isNumber = (value: unknown): value is number =>
  typeof value === "number";
export const isBoolean = (value: unknown): value is boolean =>
  typeof value === "boolean";

export function nullable<T>(guard: Guard<T>): Guard<T | null> {
  return (value, trace): value is T | null =>
    value === null || guard(value, trace);
}

export function optional<T>(guard: Guard<T>): Guard<T | undefined> {
  return (value, trace): value is T | undefined =>
    value === undefined || guard(value, trace);
}

export function oneOf<const T extends string | number>(
  ...choices: readonly T[]
): Guard<T> {
  return (value): value is T => choices.some((choice) => choice === value);
}

function noteAt(trace: GuardTrace | undefined, place: string): false {
  if (trace !== undefined) {
    const isJoinedByDot = trace.path !== "" && !trace.path.startsWith("[");
    trace.path = `${place}${isJoinedByDot ? "." : ""}${trace.path}`;
  }
  return false;
}

export function arrayOf<T>(guard: Guard<T>): Guard<T[]> {
  return (value, trace): value is T[] => {
    if (!Array.isArray(value)) return false;
    for (let index = 0; index < value.length; index += 1) {
      if (!guard(value[index], trace)) return noteAt(trace, `[${index}]`);
    }
    return true;
  };
}

/** An array of exactly the given length, such as the four sides of a box. */
export function tupleOf<T extends readonly unknown[]>(guards: {
  readonly [Index in keyof T]: Guard<T[Index]>;
}): Guard<T> {
  return (value, trace): value is T => {
    if (!Array.isArray(value) || value.length !== guards.length) return false;
    return guards.every(
      (guard, index) =>
        guard(value[index], trace) || noteAt(trace, `[${index}]`),
    );
  };
}

export function recordOf<T>(guard: Guard<T>): Guard<Record<string, T>> {
  return (value, trace): value is Record<string, T> => {
    if (!isRecord(value)) return false;
    for (const key of Object.keys(value)) {
      if (!guard(value[key], trace)) return noteAt(trace, key);
    }
    return true;
  };
}

/** An object with the given fields; further fields are allowed. */
export function objectOf<T extends object>(fields: FieldGuards<T>): Guard<T> {
  const entries = Object.entries<Guard<unknown>>(fields);
  return (value, trace): value is T => {
    if (!isRecord(value)) return false;
    for (const [key, guard] of entries) {
      if (!guard(value[key], trace)) return noteAt(trace, key);
    }
    return true;
  };
}

/** One of several objects told apart by the text in the field of the given name. */
export function variantOf<T extends object>(
  field: string,
  variants: Readonly<Record<string, Guard<T>>>,
): Guard<T> {
  return (value, trace): value is T => {
    if (!isRecord(value)) return false;
    const kind = value[field];
    const guard =
      typeof kind === "string" && Object.hasOwn(variants, kind)
        ? variants[kind]
        : undefined;
    return guard === undefined ? noteAt(trace, field) : guard(value, trace);
  };
}

/**
 * Returns the value typed as T, or throws an error naming its source and the place that did not match.
 */
export function checked<T>(guard: Guard<T>, value: unknown, source: string): T {
  const trace: GuardTrace = { path: "" };
  if (guard(value, trace)) return value;
  throw new UnexpectedDataError(
    `Unexpected data from ${source}${trace.path === "" ? "" : ` at ${trace.path}`}`,
  );
}

/**
 * Parses JSON text into T, or returns null when it is not JSON or does not match.
 */
export function parsedOrNull<T>(guard: Guard<T>, text: string): T | null {
  try {
    const value: unknown = JSON.parse(text);
    return guard(value) ? value : null;
  } catch {
    return null;
  }
}
