import { describe, expect, it } from "vitest";
import { classUseNoteOf } from "@/domain/classUse";

describe("classUseNoteOf", () => {
  it("says nothing when the model reads the prompts of the classes", () => {
    expect(classUseNoteOf("classes")).toBeUndefined();
  });

  it("says which prompts are read by a model taking marks only", () => {
    expect(classUseNoteOf("marks")).toBe("only clicks and boxes");
  });

  it("says that the classes are not used when everything is segmented", () => {
    expect(classUseNoteOf("automatic")).toBe("not used");
  });
});
