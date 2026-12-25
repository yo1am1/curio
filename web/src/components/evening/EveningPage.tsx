import { useMutation } from "@tanstack/react-query";
import { Moon } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useId, useRef, useState, type RefObject } from "react";

import { postJson } from "../../api/client";
import { useServed } from "../../api/queries";
import type { EveningPlan, EveningRequest, EveningSwap, OutfitSlot } from "../../api/types";
import { usePageState } from "../../state/pageState";
import { useStores } from "../../state/stores";
import { useStore } from "../../state/store";
import { eveningTastes } from "../../state/session";
import { Button } from "../../ui/Button";
import { Segmented } from "../../ui/Segmented";
import { Toggle } from "../../ui/Toggle";
import { useToast } from "../../ui/toast";
import { PageHeader } from "../shell/PageHeader";
import { EveningPlanView } from "./EveningPlanView";
import { OCCASIONS, type Part, type SwapMode } from "./plan";
import styles from "./EveningPage.module.css";
import { SaveEveningDialog } from "./SaveEveningDialog";

const AUDIENCES = [
  { value: "women", label: "Women" },
  { value: "men", label: "Men" },
] as const;

type Audience = (typeof AUDIENCES)[number]["value"];
const isAudience = (value: unknown): value is Audience | null =>
  value === null || AUDIENCES.some((audience) => audience.value === value);

/** What a screen reader hears when a new plan arrives. */
function announcement(plan: EveningPlan): string {
  const names = [
    plan.outfit ? "an outfit" : null,
    plan.book?.book.title,
    plan.drink?.cocktail.name,
  ].filter((name) => name != null);
  if (!names.length) return "No part of the evening could be planned.";
  const last = names.pop();
  return `Your evening is ready: ${names.length ? `${names.join(", ")} and ` : ""}${last}.`;
}

/** How much of a new plan must show before the page leaves the scroll position alone. */
const PLAN_IN_VIEW = 160;

/** Mounted with each new plan (not with a swap, or a plan restored after a reload): scrolls to
 * the plan when it landed out of sight, as it does below the form on a phone. */
function ScrollToPlan({ target }: { target: RefObject<HTMLElement | null> }) {
  useEffect(() => {
    const top = target.current?.getBoundingClientRect().top ?? 0;
    if (top >= 0 && top <= window.innerHeight - PLAN_IN_VIEW) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    target.current?.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
  }, [target]);
  return null;
}

export function EveningPage() {
  const stores = useStores();
  const { next: takeNumber, isLatest } = stores.planRequests;
  const plan = useStore(stores.plan, (p) => p);
  const toast = useToast();
  const domains = useServed();
  const served = domains.get("evening");
  // Without the fashion catalog the plan has no outfit, so its controls are not offered.
  const outfits = domains.get("fashion")?.enabled ?? false;
  const [occasion, setOccasion] = usePageState("evening.occasion", "");
  const [useBudget, setUseBudget] = usePageState("evening.use-budget", false);
  const [budget, setBudget] = usePageState("evening.budget", 100);
  const [audience, setAudience] = usePageState<Audience | null>(
    "evening.audience",
    null,
    isAudience,
  );
  const [alcoholFree, setAlcoholFree] = usePageState("evening.alcohol-free", false);
  const [error, setError] = useState<string | null>(null);
  const [planKey, setPlanKey] = useState(0);
  const [saving, setSaving] = useState(false);
  const [swapping, setSwapping] = useState<string | null>(null);
  const [status, setStatus] = useState("");
  const result = useRef<HTMLElement>(null);
  const occasionId = useId();
  const budgetId = useId();

  function show(next: EveningPlan) {
    stores.plan.set(next);
    // The evening's chat works on the same plan ("another drink").
    stores.session.set((session) => ({ ...session, evening: next.state }));
  }

  const planning = useMutation({
    mutationFn: (body: EveningRequest) => postJson<EveningPlan>("/evening/plan", body),
    onMutate: takeNumber,
    onSuccess: (next, _body, number) => {
      if (!isLatest(number)) return;
      show(next);
      setPlanKey((key) => key + 1);
      setStatus(announcement(next));
    },
    onError: (failure, _body, number) => {
      if (isLatest(number)) setError(failure.message);
    },
  });

  const swapping_ = useMutation({
    mutationFn: (body: EveningSwap) => postJson<EveningPlan>("/evening/swap", body),
    onMutate: takeNumber,
    onSuccess: (next, _body, number) => {
      if (!isLatest(number)) return;
      show(next);
      if (next.change) toast(next.change, "info");
    },
    onError: (failure, _body, number) => {
      if (isLatest(number)) toast(failure.message, "error");
    },
    onSettled: (_next, _failure, _body, number) => {
      if (isLatest(number)) setSwapping(null);
    },
  });

  function submit(event?: { preventDefault: () => void }, chosen?: string) {
    event?.preventDefault();
    const text = (chosen ?? occasion).trim();
    if (text.length < 2) {
      setError("Tell Curio the occasion first, e.g. “date night”.");
      return;
    }
    setError(null);
    const body: EveningRequest = {
      occasion: text.slice(0, 200),
      ...eveningTastes(stores.session.get()),
    };
    if (outfits && useBudget) body.budget = budget || 100;
    if (outfits && audience) body.audience = audience;
    if (alcoholFree) body.alcohol_free = true;
    setStatus("");
    setSwapping(null);
    planning.mutate(body);
  }

  function swap(part: Part, slot?: OutfitSlot["slot"], mode: SwapMode = "other") {
    if (!plan) return;
    const body: EveningSwap = { evening: plan.state, part, mode } as EveningSwap;
    if (slot) body.slot = slot;
    const tastes = eveningTastes(stores.session.get());
    if (Object.keys(tastes).length) body.tastes = tastes;
    setStatus("");
    setSwapping(slot ? `${part}:${slot}` : part);
    swapping_.mutate(body);
  }

  return (
    <div className={styles.page}>
      <PageHeader
        title="Plan my evening"
        intro={`Tell Curio the occasion. It plans ${outfits ? "an outfit, a book" : "a book"} and a drink around one theme, and says why they go together.`}
      />
      <form className={styles.form} onSubmit={submit} aria-label="Plan an evening">
        <div className={styles.chips} role="group" aria-label="Occasions">
          {OCCASIONS.map((chip) => (
            <Button
              key={chip}
              variant="pill"
              size="sm"
              pressed={occasion === chip}
              onClick={() => {
                // A chip is a whole request: it fills the field and plans at once.
                setOccasion(chip);
                submit(undefined, chip);
              }}
            >
              {chip}
            </Button>
          ))}
        </div>
        <div className={styles.field}>
          <label htmlFor={occasionId} className={styles.label}>
            Occasion
          </label>
          <input
            id={occasionId}
            className={styles.input}
            value={occasion}
            maxLength={200}
            placeholder="Describe the evening, e.g. “rainy Sunday in”"
            autoComplete="off"
            onChange={(event) => {
              setOccasion(event.target.value);
            }}
          />
        </div>
        <div className={styles.controls}>
          {outfits ? (
            <>
              <div className={styles.budget}>
                <Toggle checked={useBudget} onChange={setUseBudget}>
                  Outfit budget
                </Toggle>
                <label htmlFor={budgetId} className="visually-hidden">
                  Budget (€)
                </label>
                <div className={styles.money} data-disabled={useBudget ? undefined : "true"}>
                  <span aria-hidden="true">€</span>
                  <input
                    id={budgetId}
                    type="number"
                    inputMode="numeric"
                    min={10}
                    max={5000}
                    step={10}
                    value={budget}
                    disabled={!useBudget}
                    onChange={(event) => {
                      setBudget(Math.min(5000, Math.max(0, Number(event.target.value))));
                    }}
                  />
                </div>
              </div>
              <div className={styles.audience}>
                <span className={styles.controlLabel} id={`${budgetId}-for`}>
                  Outfit for
                </span>
                <Segmented
                  label="Outfit for"
                  options={AUDIENCES}
                  value={audience}
                  allowNone
                  size="sm"
                  onChange={(value) => {
                    setAudience(audience === value ? null : value);
                  }}
                />
              </div>
            </>
          ) : null}
          <Toggle checked={alcoholFree} onChange={setAlcoholFree}>
            Alcohol-free
          </Toggle>
        </div>
        <div className={styles.submit}>
          <Button
            type="submit"
            variant="primary"
            size="lg"
            icon={<Moon />}
            aria-disabled={planning.isPending}
          >
            {planning.isPending ? "Planning…" : "Plan my evening"}
          </Button>
          {error ? (
            <p className={styles.error} role="alert">
              {error}
            </p>
          ) : null}
        </div>
      </form>
      {served?.enabled && served.hint ? (
        <p className={styles.hint} role="note">
          {served.hint}
        </p>
      ) : null}
      <p className="visually-hidden" role="status" data-testid="evening-status">
        {status}
      </p>
      <section
        ref={result}
        className={styles.result}
        aria-label="Your evening"
        aria-busy={planning.isPending}
      >
        <AnimatePresence mode="wait" initial={false}>
          {plan ? (
            <motion.div
              key="plan"
              initial={{ opacity: 0 }}
              animate={{ opacity: planning.isPending ? 0.45 : 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.25 }}
            >
              {planKey ? <ScrollToPlan key={planKey} target={result} /> : null}
              <EveningPlanView
                plan={plan}
                planKey={String(planKey)}
                actions={{
                  kind: "page",
                  swap,
                  busy: swapping,
                  waiting: planning.isPending || swapping !== null,
                  save: () => {
                    setSaving(true);
                  },
                }}
              />
              <SaveEveningDialog
                plan={plan}
                open={saving}
                onClose={() => {
                  setSaving(false);
                }}
              />
            </motion.div>
          ) : (
            <motion.div key="empty" className={styles.empty} exit={{ opacity: 0 }}>
              <div className={styles.ghosts} aria-hidden="true">
                <span />
                <span />
                <span />
              </div>
              <p>
                {planning.isPending
                  ? "Planning your evening…"
                  : "Pick an occasion above, or describe your own, to see a plan."}
              </p>
            </motion.div>
          )}
        </AnimatePresence>
      </section>
    </div>
  );
}
