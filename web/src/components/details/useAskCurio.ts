import { useLocation, useNavigate } from "react-router";

import { useServed } from "../../api/queries";
import type { Domain } from "../../api/types";
import { askPath } from "../../domains/registry";
import { useDetails } from "./DetailsContext";

/** "Ask Curio about it": close the dialog and send `message` in `domain`'s chat. Null when
 * that chat is not available on this server. */
export function useAskCurio(domain: Domain): ((message: string) => void) | null {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { leave, close } = useDetails();
  const served = useServed().get(domain);
  if (!served?.enabled || !served.chat_enabled) return null;
  return (message: string) => {
    const ask = () => navigate(askPath(domain), { replace: true, state: { ask: message } });
    if (pathname === askPath(domain)) {
      // Opened in this very chat: replacing the dialog's entry would leave the chat in the
      // history twice, so go back to the chat's own entry and ask there.
      window.addEventListener("popstate", () => void ask(), { once: true });
      close();
      return;
    }
    leave();
    // Replaces the dialog's history entry, so Back returns to the page it was opened from.
    void ask();
  };
}
