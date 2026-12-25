import { Sparkles } from "lucide-react";

import browse from "../browse/Browse.module.css";

/** Which remembered tastes the page applies, so a filtered result is never a surprise. `avoided`
 * is what the request leaves out, without the ingredients the visitor picked. */
export function TastesNote({ alcoholFree, avoided }: { alcoholFree: boolean; avoided: string[] }) {
  const parts: string[] = [];
  if (alcoholFree) parts.push("alcohol-free unless you choose otherwise");
  if (avoided.length) {
    parts.push(`no ${avoided.join(", ")}`);
  }
  if (!parts.length) return null;
  return (
    <p className={browse.note} data-testid="tastes-note">
      <Sparkles size={14} aria-hidden="true" />
      Your remembered tastes apply: {parts.join(" · ")}.
    </p>
  );
}
