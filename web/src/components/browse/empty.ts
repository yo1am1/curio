/** The search page's words when the server cannot read any of the query. */
export const ENGLISH_ONLY =
  "The catalog is searched in English, and nothing in your search could be read. Describe it in English words.";

/** Whether the catalog's search can read any of `text` (it needs Latin letters or digits). */
export function isReadable(text: string): boolean {
  return !text || /[\p{Script=Latin}0-9]/u.test(text);
}
