import { describe, expect, it, vi } from "vitest";
import { FollowingValue } from "./followingValue";

describe("FollowingValue", () => {
  it("releases at once when the leader is current", () => {
    const onReleased = vi.fn();
    const following = new FollowingValue<string>(onReleased);
    following.startFollower();
    following.settleFollower("results", true);
    expect(onReleased).toHaveBeenCalledExactlyOnceWith("results");
  });

  it("is released by the load under way when no further change waits", () => {
    const onReleased = vi.fn();
    const following = new FollowingValue<string>(onReleased);
    following.startLeader();
    following.startFollower();
    following.settleFollower("results", false);
    following.settleLeader(true);
    expect(onReleased).toHaveBeenCalledExactlyOnceWith("results");
  });

  it("waits for the next load while the leader is outdated", () => {
    const onReleased = vi.fn();
    const following = new FollowingValue<string>(onReleased);
    following.startLeader();
    following.startFollower();
    following.settleFollower("results", false);
    following.settleLeader(false);
    expect(onReleased).not.toHaveBeenCalled();
    following.startLeader();
    following.settleLeader(false);
    expect(onReleased).toHaveBeenCalledExactlyOnceWith("results");
  });

  it("releases only the newest value", () => {
    const onReleased = vi.fn();
    const following = new FollowingValue<string>(onReleased);
    following.startFollower();
    following.settleFollower("old", false);
    following.startFollower();
    following.settleFollower("new", false);
    following.startLeader();
    following.settleLeader(false);
    expect(onReleased).toHaveBeenCalledExactlyOnceWith("new");
  });
});
