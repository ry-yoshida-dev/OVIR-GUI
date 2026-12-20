/** Dot drawn at the top right of the page's own tab icon, inside its 16-unit view box. */
const MARK = "<circle cx='12.5' cy='3.5' r='3.5' fill='#e5484d' stroke='#ffffff' stroke-width='1'/>";

/** Encoded closing tag of the inline SVG icon, before which the dot is drawn. */
const ENCODED_SVG_END = "%3C/svg%3E";

/**
 * Shows or hides a dot on the tab icon, which tells without words that something finished while the tab was away.
 *
 * The page's icon is an inline SVG; an icon of another kind is left as it is.
 */
export function showTabIconMark(isShown: boolean): void {
  const link = document.querySelector<HTMLLinkElement>("link[rel='icon']");
  if (link === null) return;
  const plain = link.dataset.plainHref ?? link.getAttribute("href") ?? "";
  if (!plain.endsWith(ENCODED_SVG_END)) return;
  link.dataset.plainHref = plain;
  const marked = `${plain.slice(0, -ENCODED_SVG_END.length)}${encodeURIComponent(MARK)}${ENCODED_SVG_END}`;
  link.setAttribute("href", isShown ? marked : plain);
}
