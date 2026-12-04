// What the review page needs of the page script's own ordering: the roles, the item type and the
// order things are read in, so the owner's verdict is ordered exactly as a reading is.

import type { Role } from "./page/pieces";

export type { Item, Role } from "./page/pieces";
export { readOrder } from "./page/header";

export const ROLES: Role[] = ["section", "headline", "standfirst", "byline", "date", "body"];
