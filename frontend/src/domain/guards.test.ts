import { describe, expect, it } from "vitest";
import {
  arrayOf,
  checked,
  isNumber,
  isString,
  nullable,
  objectOf,
  oneOf,
  optional,
  parsedOrNull,
  recordOf,
  tupleOf,
  UnexpectedDataError,
  variantOf,
} from "./guards";

interface Reading {
  name: string;
  values: readonly (number | null)[];
  unit?: "m" | "s";
}

const isReading = objectOf<Reading>({
  name: isString,
  values: arrayOf(nullable(isNumber)),
  unit: optional(oneOf("m", "s")),
});

describe("checked", () => {
  it("returns the value itself when it matches", () => {
    const value = { name: "a", values: [1, null], more: true };
    expect(checked(isReading, value, "GET /api/readings")).toBe(value);
  });

  it("names the source and the place that does not match", () => {
    const value = { readings: [{ name: "a", values: [] }, { name: "b", values: [1, "2"] }] };
    const guard = objectOf<{ readings: Reading[] }>({ readings: arrayOf(isReading) });
    expect(() => checked(guard, value, "GET /api/readings")).toThrow(
      new UnexpectedDataError("Unexpected data from GET /api/readings at readings[1].values[1]"),
    );
  });

  it("names a missing field and an unknown choice", () => {
    expect(() => checked(isReading, { values: [] }, "x")).toThrow("at name");
    expect(() => checked(isReading, { name: "a", values: [], unit: "kg" }, "x")).toThrow("at unit");
    expect(() => checked(isReading, null, "x")).toThrow("Unexpected data from x");
  });
});

describe("guards", () => {
  it("checks the length and members of a tuple", () => {
    const isPoint = tupleOf<[number, number]>([isNumber, isNumber]);
    expect(isPoint([1, 2])).toBe(true);
    expect(isPoint([1, 2, 3])).toBe(false);
    expect(isPoint([1, "2"])).toBe(false);
  });

  it("checks every value of a record", () => {
    expect(recordOf(isNumber)({ a: 1, b: 2 })).toBe(true);
    expect(recordOf(isNumber)({ a: 1, b: null })).toBe(false);
    expect(recordOf(isNumber)([1])).toBe(false);
  });

  it("chooses the variant by its field, ignoring inherited names", () => {
    type Shape = { kind: "dot"; size: number } | { kind: "text"; text: string };
    const isShape = variantOf<Shape>("kind", {
      dot: objectOf({ kind: oneOf("dot"), size: isNumber }),
      text: objectOf({ kind: oneOf("text"), text: isString }),
    });
    expect(isShape({ kind: "dot", size: 1 })).toBe(true);
    expect(isShape({ kind: "text", size: 1 })).toBe(false);
    expect(isShape({ kind: "toString" })).toBe(false);
  });
});

describe("parsedOrNull", () => {
  it("parses matching JSON and refuses the rest", () => {
    expect(parsedOrNull(arrayOf(isNumber), "[1,2]")).toEqual([1, 2]);
    expect(parsedOrNull(arrayOf(isNumber), '["1"]')).toBeNull();
    expect(parsedOrNull(arrayOf(isNumber), "[1,")).toBeNull();
  });
});
