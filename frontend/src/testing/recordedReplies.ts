import { checked, type Guard } from "@/domain/guards";

/** Replies of the server recorded by its own tests under `tests/golden`, by file name without `.json`. */
const RECORDED = Object.fromEntries(
  Object.entries(
    import.meta.glob<object>("../../../tests/golden/*.json", {
      eager: true,
      import: "default",
    }),
  ).map(([path, document]) => [path.slice(path.lastIndexOf("/") + 1, -".json".length), document]),
);

/** Parts that differ between runs are recorded as a placeholder; these stand in for the ones that are not text. */
const STAND_INS: Readonly<Record<string, unknown>> = {
  devices: [],
  precisions: [],
  is_installed: true,
};

/** Every recorded reply by name, with its placeholders replaced so that it has the types of the API. */
export function recordedReplies(): ReadonlyMap<string, object> {
  return new Map(Object.entries(RECORDED).map(([name, document]) => [name, withStandIns(document)]));
}

/** One recorded reply, checked against the guard of its kind. */
export function recordedReply<T>(name: string, guard: Guard<T>): T {
  const document = RECORDED[name];
  if (document === undefined) throw new RangeError(`No reply is recorded as ${name}`);
  return checked(guard, withStandIns(document), name);
}

function withStandIns(document: object): object {
  const replaced = JSON.parse(JSON.stringify(document), (key, value: unknown) =>
    value === "<volatile>" && key in STAND_INS ? STAND_INS[key] : value,
  ) as object;
  // The version of a whole document is a number, the version of a picture is text.
  return "version" in replaced ? { ...replaced, version: 1 } : replaced;
}
