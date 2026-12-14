import { describe, expect, it } from "vitest";
import {
  type PromptCapabilities,
  promptInputKindsOf,
  promptInputsAcross,
} from "@/domain/promptInputs";

function model(overrides: Partial<PromptCapabilities>): PromptCapabilities {
  return { query_kinds: [], is_everything_supported: false, is_tracking_supported: false, ...overrides };
}

describe("promptInputKindsOf", () => {
  it("accepts the query kinds of a class-prompted model", () => {
    expect(promptInputKindsOf(model({ query_kinds: ["text", "visual"] }))).toEqual(
      new Set(["text", "visual"]),
    );
  });

  it("adds everything and video tracking to the query kinds of a model offering them", () => {
    expect(
      promptInputKindsOf(
        model({ query_kinds: ["text", "mark"], is_everything_supported: true, is_tracking_supported: true }),
      ),
    ).toEqual(new Set(["text", "mark", "everything", "video"]));
  });

  it("accepts nothing for a model without query kinds", () => {
    expect(promptInputKindsOf(model({}))).toEqual(new Set());
  });
});

describe("promptInputsAcross", () => {
  it("lists the inputs of all models once each, in the fixed order", () => {
    const inputs = promptInputsAcross([
      model({ query_kinds: ["mark", "text"], is_tracking_supported: true }),
      model({ is_everything_supported: true }),
      model({ query_kinds: ["exemplar", "text"] }),
    ]);
    expect(inputs.map((input) => input.kind)).toEqual(["everything", "text", "exemplar", "mark", "video"]);
  });

  it("gives every input a label and a hint", () => {
    const inputs = promptInputsAcross([
      model({ query_kinds: ["text", "visual", "exemplar", "mark"], is_tracking_supported: true }),
      model({ is_everything_supported: true }),
    ]);
    expect(inputs).toHaveLength(6);
    for (const input of inputs) {
      expect(input.label).not.toBe("");
      expect(input.hint).not.toBe("");
    }
  });

  it("returns no inputs for no models", () => {
    expect(promptInputsAcross([])).toEqual([]);
  });
});
