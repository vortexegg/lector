// What a reading reads, in order: shared by the offline run (what the prototype reads) and the
// review page (the owner's verdict), so the two can be compared item for item.

export type Role = "section" | "headline" | "standfirst" | "byline" | "date" | "body";
export const ROLES: Role[] = ["section", "headline", "standfirst", "byline", "date", "body"];

export interface Item {
  role: Role;
  text: string;
  // Stream offsets [start, end) for a placed item; absent for one read without a highlight.
  at?: [number, number];
  code?: boolean;
}

/** Placed items in page order, with the unplaced ones put where a listener expects them: a
 * section label first, then the headline, and anything else after the last header item. */
export function readOrder(placed: Item[], unplaced: Item[]): Item[] {
  const out = [...placed].sort((a, b) => (a.at?.[0] ?? 0) - (b.at?.[0] ?? 0));
  // A byline or date a site puts above the headline is read after the header, as a listener
  // expects, so it joins the unplaced ones.
  const headline = out.findIndex((it) => it.role === "headline");
  const above = out.slice(0, Math.max(0, headline)).filter((it) => it.role === "byline" || it.role === "date");
  for (const item of above) out.splice(out.indexOf(item), 1);
  unplaced = [...above, ...unplaced];
  for (const item of [...unplaced].sort((a, b) => ROLES.indexOf(a.role) - ROLES.indexOf(b.role))) {
    if (item.role === "section") out.unshift(item);
    else if (item.role === "headline") {
      const at = out.findIndex((it) => it.role !== "section");
      out.splice(at < 0 ? out.length : at, 0, item);
    } else {
      let at = 0;
      out.forEach((it, i) => {
        if (it.role !== "body") at = i + 1;
      });
      out.splice(at, 0, item);
    }
  }
  return out;
}
