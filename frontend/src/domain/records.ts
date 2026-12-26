/**
 * Returns a copy of the record with the key set to the value, or without the key when the value is null.
 */
export function withEntry<Value>(
  record: Readonly<Record<string, Value>>,
  key: string,
  value: Value | null,
): Record<string, Value> {
  const { [key]: _removed, ...rest } = record;
  return value === null ? rest : { ...record, [key]: value };
}

/** Value a record holds itself, so that names every object knows, such as "constructor", are not found in it. */
export function ownValueOf<Value>(record: Readonly<Record<string, Value>>, key: string): Value | undefined {
  return Object.hasOwn(record, key) ? record[key] : undefined;
}
