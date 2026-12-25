import { createContext, useContext } from "react";

import type { Domain, EveningPlan } from "../api/types";
import { type ChatState, loadChatSession, loadChats, saveChats } from "./chat";
import { loadSession, saveSession, SESSION_KEY, type Session } from "./session";
import {
  browserStorage,
  createStore,
  readStorage,
  type Store,
  useStore,
  writeStorage,
} from "./store";

const PLAN_KEY = "curio.evening-plan.v1";

export interface AppStores {
  session: Store<Session>;
  chats: Store<ChatState>;
  /** The Plan my evening page's current plan (the API's reply). */
  plan: Store<EveningPlan | null>;
  /** This tab's chat session id, sent with every chat request (`session_id`). */
  chatSession: string;
  /** Each domain's running chat turn. Kept here, not in the chat page, so a turn can still be
   * cancelled after the visitor left the page and came back. */
  turns: Map<Domain, AbortController>;
  /** Numbers the planner page's requests, so an older reply never replaces a newer one. */
  planRequests: { next: () => number; isLatest: (request: number | undefined) => boolean };
}

function numberRequests(): AppStores["planRequests"] {
  let latest = 0;
  return { next: () => (latest += 1), isLatest: (request) => request === latest };
}

export function createAppStores(
  local: Storage | undefined = browserStorage("localStorage"),
  tab: Storage | undefined = browserStorage("sessionStorage"),
): AppStores {
  return {
    session: createStore(loadSession(local), (session) => {
      saveSession(local, session);
    }),
    chats: createStore(loadChats(tab), (chats) => {
      saveChats(tab, chats);
    }),
    plan: createStore((readStorage(tab, PLAN_KEY) as EveningPlan | null) ?? null, (plan) => {
      writeStorage(tab, PLAN_KEY, plan);
    }),
    chatSession: loadChatSession(tab),
    turns: new Map(),
    planRequests: numberRequests(),
  };
}

/** Follow what other tabs save to the session, so two open tabs do not overwrite each other's
 * lists. The current outfit and evening stay this tab's own: they belong to its conversation
 * and its plan, which are kept per tab. Returns how to stop. */
export function followOtherTabs(
  { session }: AppStores,
  local: Storage | undefined = browserStorage("localStorage"),
): () => void {
  const onStorage = (event: StorageEvent) => {
    // A null key means the whole storage was cleared.
    if (event.key !== SESSION_KEY && event.key !== null) return;
    const { outfit, evening } = session.get();
    session.load({ ...loadSession(local), outfit, evening });
  };
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener("storage", onStorage);
  };
}

export const StoresContext = createContext<AppStores | null>(null);

export function useStores(): AppStores {
  const stores = useContext(StoresContext);
  if (!stores) throw new Error("useStores needs an <AppStateProvider>.");
  return stores;
}

export function useSession<R>(select: (session: Session) => R): R {
  return useStore(useStores().session, select);
}

export function useChats<R>(select: (chats: ChatState) => R): R {
  return useStore(useStores().chats, select);
}
