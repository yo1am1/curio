import { ArrowLeft } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { Button } from "../../ui/Button";
import { Dialog } from "../../ui/Dialog";
import { CompareView } from "../compare/CompareView";
import { BookDetails } from "./BookDetails";
import { CocktailDetails } from "./CocktailDetails";
import { DetailsContext, type DetailTarget } from "./DetailsContext";
import { ProductDetails } from "./ProductDetails";

const TITLES = {
  product: "Product details",
  cocktail: "Recipe",
  book: "Book",
  compare: "Compare",
} as const;

/** The open items, kept in the browser's history entry: Back closes the dialog before it leaves
 * the page, and Forward or a reload opens it again. The router's own state stays as it is. */
const HISTORY_KEY = "curioDetails";

function storedStack(): DetailTarget[] {
  const state = window.history.state as Record<string, unknown> | null;
  const stack = state?.[HISTORY_KEY];
  return Array.isArray(stack) ? (stack as DetailTarget[]) : [];
}

function storeStack(stack: DetailTarget[], how: "pushState" | "replaceState") {
  const state = window.history.state as Record<string, unknown> | null;
  window.history[how]({ ...state, [HISTORY_KEY]: stack }, "");
}

/** One dialog for every item: products, recipes and books. Related items opened from inside
 * stack in the same history entry, so the dialog's "Back" returns to the item before and the
 * browser's closes the dialog. */
export function DetailsProvider({ children }: { children: ReactNode }) {
  const [stack, setStack] = useState<DetailTarget[]>(storedStack);
  const [title, setTitle] = useState<{ key: string; text: string } | null>(null);
  // The latest stack for the handlers: the closing dialog still shows its old buttons, and a
  // second press must not go back a second time.
  const latest = useRef(stack);
  const show = useCallback((next: DetailTarget[]) => {
    latest.current = next;
    setStack(next);
  }, []);
  useEffect(() => {
    const onPopState = () => {
      show(storedStack());
    };
    window.addEventListener("popstate", onPopState);
    return () => {
      window.removeEventListener("popstate", onPopState);
    };
  }, [show]);

  const open = useCallback(
    (target: DetailTarget) => {
      const next = [...latest.current, target].slice(-8);
      storeStack(next, latest.current.length ? "replaceState" : "pushState");
      show(next);
    },
    [show],
  );
  const close = useCallback(() => {
    if (!latest.current.length) return;
    show([]);
    window.history.back();
  }, [show]);
  const back = useCallback(() => {
    if (latest.current.length < 2) return;
    const next = latest.current.slice(0, -1);
    storeStack(next, "replaceState");
    show(next);
  }, [show]);
  const leave = useCallback(() => {
    show([]);
  }, [show]);
  const api = useMemo(() => ({ open, leave, close }), [open, leave, close]);
  const target = stack[stack.length - 1];
  const key = target
    ? `${target.kind}-${target.kind === "compare" ? target.domain : target.id}-${stack.length}`
    : "none";
  const onTitle = useCallback(
    (text: string) => {
      setTitle({ key, text });
    },
    [key],
  );

  return (
    <DetailsContext.Provider value={api}>
      {children}
      <Dialog
        open={!!target}
        onClose={close}
        size="lg"
        title={title?.key === key ? title.text : target ? TITLES[target.kind] : ""}
        titleHidden
      >
        {stack.length > 1 ? (
          <Button variant="ghost" size="sm" icon={<ArrowLeft />} onClick={back}>
            Back
          </Button>
        ) : null}
        {target?.kind === "product" ? (
          <ProductDetails key={key} id={target.id} onTitle={onTitle} />
        ) : null}
        {target?.kind === "cocktail" ? (
          <CocktailDetails key={key} id={target.id} onTitle={onTitle} />
        ) : null}
        {target?.kind === "compare" ? (
          <CompareView key={key} domain={target.domain} onTitle={onTitle} />
        ) : null}
        {target?.kind === "book" ? (
          <BookDetails key={key} id={target.id} pair={target.pair} onTitle={onTitle} />
        ) : null}
      </Dialog>
    </DetailsContext.Provider>
  );
}
