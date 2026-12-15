/**
 * Runs edits one after another in the order they were made, so that a later edit starts from what the earlier ones left
 * behind. A failed edit does not hold up the ones after it.
 */
export class EditQueue {
  private last: Promise<unknown> = Promise.resolve();

  add<Result>(edit: () => Promise<Result>): Promise<Result> {
    const result = this.last.then(edit);
    this.last = result.catch(() => undefined);
    return result;
  }
}
