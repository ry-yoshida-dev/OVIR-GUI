import { describe, expect, it } from "vitest";
import { EditQueue } from "@/domain/editQueue";

describe("EditQueue", () => {
  it("starts an edit only once the one before has finished", async () => {
    const queue = new EditQueue();
    const log: string[] = [];
    const edit = (name: string, milliseconds: number) => async () => {
      log.push(`${name} starts`);
      await new Promise((resolve) => setTimeout(resolve, milliseconds));
      log.push(`${name} ends`);
    };
    await Promise.all([queue.add(edit("slow", 5)), queue.add(edit("fast", 0))]);
    expect(log).toEqual(["slow starts", "slow ends", "fast starts", "fast ends"]);
  });

  it("goes on after a failed edit, reporting it to whoever made it", async () => {
    const queue = new EditQueue();
    const failed = queue.add(() => Promise.reject(new Error("refused")));
    const next = queue.add(() => Promise.resolve(2));
    await expect(failed).rejects.toThrow("refused");
    await expect(next).resolves.toBe(2);
  });
});
