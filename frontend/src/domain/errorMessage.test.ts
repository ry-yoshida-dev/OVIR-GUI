import { describe, expect, it } from "vitest";
import { errorMessage } from "@/domain/errorMessage";

describe("errorMessage", () => {
  it("reads the message of an error", () => {
    expect(errorMessage(new TypeError("broken"))).toBe("broken");
  });

  it("writes anything else thrown as text", () => {
    expect(errorMessage("plain")).toBe("plain");
    expect(errorMessage(42)).toBe("42");
    expect(errorMessage(null)).toBe("null");
  });
});
