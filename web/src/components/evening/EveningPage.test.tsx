import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { EveningPlan } from "../../api/types";
import { book, cocktail, product } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { EveningPage } from "./EveningPage";

const HINT = "The outfit needs the fashion data.";
const domains = (fashion: boolean) => [
  { id: "fashion", label: "Fashion", enabled: fashion, chat_enabled: true, item_count: 1 },
  {
    id: "evening",
    label: "Evening",
    enabled: true,
    chat_enabled: true,
    item_count: 2,
    hint: fashion ? null : HINT,
  },
];

function plan(occasion: string, id: number, overrides: Partial<EveningPlan> = {}): EveningPlan {
  return {
    occasion,
    theme: {
      id: "cosy",
      label: "Cosy",
      icon: "cosy",
      feeling: "warm",
      evidence: `you mentioned ${occasion}`,
    },
    book: { book: book(id), reason: "Well rated." },
    drink: { cocktail: cocktail(id), reasons: ["Warm."], note: "Drink responsibly." },
    why: `${occasion} → cosy`,
    status: "partial",
    state: { occasion, theme: "cosy", alcohol_free: false, book_id: id, drink_id: id },
    ...overrides,
  } as EveningPlan;
}

function withShoes(id: number): Partial<EveningPlan> {
  const slot = { slot: "shoes", label: "Shoes", product: product(id) };
  return {
    outfit: {
      reason: "Smart.",
      outfit: { occasion: "x", total: 20, status: "complete", slots: [slot] },
    },
  } as unknown as Partial<EveningPlan>;
}

type Answer = (result: EveningPlan) => Promise<void>;

/** Serve `/domains`; every plan and swap waits until the test answers it, in any order. */
function serve(fashion = false): { bodies: Record<string, unknown>[]; answers: Answer[] } {
  const bodies: Record<string, unknown>[] = [];
  const answers: Answer[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (!url.startsWith("/evening/")) {
        return Promise.resolve(
          new Response(JSON.stringify(url === "/domains" ? domains(fashion) : {})),
        );
      }
      bodies.push(JSON.parse(init?.body as string) as Record<string, unknown>);
      return new Promise<Response>((resolve) => {
        answers.push(async (result) => {
          await act(async () => {
            resolve(new Response(JSON.stringify(result)));
            await new Promise((done) => setTimeout(done, 0));
          });
        });
      });
    }),
  );
  return { bodies, answers };
}

const chip = (name: string) => screen.getByRole("button", { name });
const part = (name: string) => screen.getByTestId(`evening-${name}`);
let scrolled = vi.fn<() => void>();
let top = 0;

beforeEach(() => {
  scrolled = vi.fn<() => void>();
  top = window.innerHeight + 100;
  vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(scrolled);
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    () => ({ top, bottom: top, left: 0, right: 0, width: 0, height: 0, x: 0, y: top }) as DOMRect,
  );
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("EveningPage", () => {
  it("shows the plan of the last occasion chosen, whatever order the replies come in", async () => {
    const { answers } = serve();
    const { stores } = renderApp(<EveningPage />);
    await userEvent.click(chip("Rainy Sunday in"));
    await userEvent.click(chip("Murder mystery night"));
    await answers[1]?.(plan("Murder mystery night", 2));
    expect(await screen.findByText("Book 2")).toBeInTheDocument();
    await answers[0]?.(plan("Rainy Sunday in", 1));
    expect(stores.plan.get()?.occasion).toBe("Murder mystery night");
    expect(screen.queryByText("Book 1")).toBeNull();
  });

  it("drops a swap's reply once a new occasion is chosen", async () => {
    const { answers } = serve();
    const { stores } = renderApp(<EveningPage />);
    await userEvent.click(chip("Date night"));
    await answers[0]?.(plan("Date night", 1));
    await userEvent.click(await screen.findByRole("button", { name: "Another book" }));
    await userEvent.click(chip("Murder mystery night"));
    // Neither saving nor swapping the old plan can start while the new one is on its way.
    expect(screen.getByRole("button", { name: "Save evening" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await userEvent.click(screen.getByRole("button", { name: "Another drink" }));
    expect(answers).toHaveLength(3);
    await answers[2]?.(plan("Murder mystery night", 3));
    await answers[1]?.(plan("Date night", 2));
    expect(stores.plan.get()?.occasion).toBe("Murder mystery night");
    expect(screen.getByRole("button", { name: "Another book" })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("scrolls to a new plan that landed out of sight, and announces it", async () => {
    const { answers } = serve();
    renderApp(<EveningPage />);
    const status = screen.getByTestId("evening-status");
    expect(status).toBeEmptyDOMElement();
    await userEvent.click(chip("Date night"));
    await answers[0]?.(plan("Date night", 1));
    await waitFor(() => {
      expect(scrolled).toHaveBeenCalledTimes(1);
    });
    expect(status).toHaveTextContent("Your evening is ready: Book 1 and Drink 1.");

    // A swap changes a part in place: no scrolling, and its own notice.
    await userEvent.click(screen.getByRole("button", { name: "Another book" }));
    await answers[1]?.(plan("Date night", 2));
    expect(await screen.findByText("Book 2")).toBeInTheDocument();
    expect(scrolled).toHaveBeenCalledTimes(1);
    expect(status).toBeEmptyDOMElement();
  });

  it("does not scroll when the plan is in view", async () => {
    top = 100;
    const { answers } = serve();
    renderApp(<EveningPage />);
    await userEvent.click(chip("Date night"));
    await answers[0]?.(plan("Date night", 1));
    expect(await screen.findByText("Book 1")).toBeInTheDocument();
    expect(scrolled).not.toHaveBeenCalled();
  });

  it("keeps the plan and every choice after a reload, without scrolling", async () => {
    const { answers, bodies } = serve();
    const first = renderApp(<EveningPage />);
    await userEvent.click(screen.getByRole("switch", { name: "Alcohol-free" }));
    await userEvent.click(chip("Date night"));
    await answers[0]?.(plan("Date night", 1));
    await screen.findByText("Book 1");
    scrolled.mockClear();
    first.unmount();

    renderApp(<EveningPage />);
    expect(await screen.findByText("Book 1")).toBeInTheDocument();
    expect(screen.getByLabelText("Occasion")).toHaveValue("Date night");
    expect(screen.getByRole("switch", { name: "Alcohol-free" })).toBeChecked();
    expect(scrolled).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Plan my evening" }));
    expect(bodies[1]).toMatchObject({ occasion: "Date night", alcohol_free: true });
  });

  it("gives the evening's chat the plan on the page", async () => {
    const { answers } = serve();
    const { stores } = renderApp(<EveningPage />);
    await userEvent.click(chip("Date night"));
    await answers[0]?.(plan("Date night", 1));
    expect(stores.session.get().evening).toMatchObject({ occasion: "Date night", book_id: 1 });
    await userEvent.click(await screen.findByRole("button", { name: "Another drink" }));
    await answers[1]?.(plan("Date night", 2));
    expect(stores.session.get().evening).toMatchObject({ book_id: 2 });
  });

  it("keeps the keyboard focus on the button that swapped a part", async () => {
    const { answers } = serve(true);
    renderApp(<EveningPage />);
    await userEvent.click(chip("Date night"));
    await answers[0]?.(plan("Date night", 1, withShoes(1)));
    const another = await screen.findByRole("button", { name: "Another book" });
    another.focus();
    await userEvent.keyboard("{Enter}");
    expect(another).toHaveFocus();
    await answers[1]?.(plan("Date night", 2, withShoes(1)));
    expect(another).toHaveFocus();

    // A swapped piece brings new buttons: the focus moves to the same one.
    const swap = within(part("outfit")).getByRole("button", { name: "Swap the shoes" });
    swap.focus();
    await userEvent.keyboard("{Enter}");
    await answers[2]?.(plan("Date night", 2, withShoes(9)));
    await waitFor(() => {
      expect(swap).not.toBeInTheDocument();
    });
    expect(within(part("outfit")).getByRole("button", { name: "Swap the shoes" })).toHaveFocus();
  });

  it("mentions an outfit in the intro only when the server has fashion", async () => {
    serve();
    const { unmount } = renderApp(<EveningPage />);
    expect(await screen.findByRole("note")).toHaveTextContent(HINT);
    expect(screen.getByText(/It plans a book and a drink around one theme/)).toBeInTheDocument();
    unmount();
    serve(true);
    renderApp(<EveningPage />);
    expect(await screen.findByText(/It plans an outfit, a book and a drink/)).toBeInTheDocument();
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("saves with the visitor's own words, naming each list", async () => {
    const { answers } = serve();
    const { stores } = renderApp(<EveningPage />);
    await userEvent.click(chip("Date night"));
    await answers[0]?.(plan("Date night", 1));
    await userEvent.click(await screen.findByRole("button", { name: "Save evening" }));
    const dialog = screen.getByRole("dialog", { name: "Save this evening?" });
    expect(dialog).toHaveTextContent("cocktail shortlist");
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(stores.session.get().readingList).toHaveLength(1);
    });
  });
});
