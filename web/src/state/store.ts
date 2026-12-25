/** A tiny external store for React's `useSyncExternalStore`, optionally persisted. */
import { useSyncExternalStore } from "react";

export interface Store<T> {
  get: () => T;
  set: (next: T | ((current: T) => T)) => void;
  /** Take a state that storage already holds (another tab wrote it): it is not written back. */
  load: (next: T) => void;
  subscribe: (listener: () => void) => () => void;
}

export function createStore<T>(initial: T, persist?: (state: T) => void): Store<T> {
  let state = initial;
  const listeners = new Set<() => void>();
  const change = (value: T) => {
    state = value;
    for (const listener of listeners) listener();
  };
  return {
    get: () => state,
    set: (next) => {
      const value = typeof next === "function" ? (next as (current: T) => T)(state) : next;
      if (Object.is(value, state)) return;
      persist?.(value);
      change(value);
    },
    load: change,
    subscribe: (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
  };
}

export function useStore<T, R>(store: Store<T>, select: (state: T) => R): R {
  return useSyncExternalStore(
    store.subscribe,
    () => select(store.get()),
    () => select(store.get()),
  );
}

/** Read JSON from web storage; missing, blocked or malformed storage gives `null`. */
export function readStorage(storage: Storage | undefined, key: string): unknown {
  try {
    const raw = storage?.getItem(key);
    return raw ? (JSON.parse(raw) as unknown) : null;
  } catch {
    return null;
  }
}

export function writeStorage(storage: Storage | undefined, key: string, value: unknown): void {
  try {
    storage?.setItem(key, JSON.stringify(value));
  } catch {
    // Private mode or a full quota: the session still works, it just is not kept.
  }
}

export function browserStorage(kind: "localStorage" | "sessionStorage"): Storage | undefined {
  try {
    return typeof window === "undefined" ? undefined : window[kind];
  } catch {
    return undefined;
  }
}
