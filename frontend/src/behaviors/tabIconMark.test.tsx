import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { showTabIconMark } from "@/behaviors/tabIconMark";

const PLAIN = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M0 0'/%3E%3C/svg%3E";

describe("showTabIconMark", () => {
  let link: HTMLLinkElement;

  beforeEach(() => {
    link = document.createElement("link");
    link.rel = "icon";
    link.setAttribute("href", PLAIN);
    document.head.append(link);
  });

  afterEach(() => link.remove());

  it("adds a dot inside the icon and takes it away again", () => {
    showTabIconMark(true);
    const marked = link.getAttribute("href") ?? "";
    expect(decodeURIComponent(marked)).toContain("<circle");
    expect(marked.endsWith("%3C/svg%3E")).toBe(true);
    showTabIconMark(true);
    expect(link.getAttribute("href")).toBe(marked);
    showTabIconMark(false);
    expect(link.getAttribute("href")).toBe(PLAIN);
  });

  it("leaves an icon that is not an inline SVG alone", () => {
    link.setAttribute("href", "/favicon.png");
    showTabIconMark(true);
    expect(link.getAttribute("href")).toBe("/favicon.png");
  });
});
