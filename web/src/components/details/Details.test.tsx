import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { book, cocktail, product } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { BookCard, CocktailCard, ProductCard } from "../cards/ItemCards";

afterEach(() => {
  vi.unstubAllGlobals();
});

/** Answers by path; a path that is missing fails with a 500. */
function api(routes: Record<string, unknown>) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      const path = url.split("?")[0] ?? url;
      return Promise.resolve(
        path in routes ? Response.json(routes[path]) : new Response("{}", { status: 500 }),
      );
    }),
  );
}

const BOOKS = {
  "/books/1": book(1),
  "/books/1/similar": [{ book: book(2), score: 1, reasons: [] }],
  "/books/1/by-author": [],
  "/books/2": book(2),
  "/books/2/similar": [],
  "/books/2/by-author": [],
};

async function openBook() {
  await userEvent.click(screen.getByRole("button", { name: "View Book 1" }));
  const dialog = await screen.findByRole("dialog");
  await within(dialog).findByRole("heading", { name: "Book 1" });
  return dialog;
}

async function browser(move: () => void) {
  await act(async () => {
    const done = new Promise((resolve) => {
      window.addEventListener("popstate", resolve, { once: true });
    });
    move();
    await done;
  });
}
const gone = () =>
  waitFor(() => {
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

describe("The details dialog and the browser's history", () => {
  it("closes on the browser's Back, and opens again on Forward", async () => {
    api(BOOKS);
    renderApp(<BookCard book={book(1)} />);
    await openBook();
    await browser(() => {
      window.history.back();
    });
    await gone();
    await browser(() => {
      window.history.forward();
    });
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("keeps a way back between stacked items, in one history entry", async () => {
    api(BOOKS);
    renderApp(<BookCard book={book(1)} />);
    const before = window.history.length;
    const dialog = await openBook();
    await userEvent.click(await within(dialog).findByRole("button", { name: /Book 2/ }));
    await within(dialog).findByRole("heading", { name: "Book 2" });
    expect(window.history.length).toBeLessThanOrEqual(before + 1);
    await userEvent.click(within(dialog).getByRole("button", { name: "Back" }));
    await within(dialog).findByRole("heading", { name: "Book 1" });
    await browser(() => {
      window.history.back();
    });
    await gone();
  });

  it("goes back once when closed, however often it is pressed", async () => {
    api(BOOKS);
    renderApp(<BookCard book={book(1)} />);
    await openBook();
    const back = vi.spyOn(window.history, "back");
    await userEvent.keyboard("{Escape}{Escape}");
    await gone();
    expect(back).toHaveBeenCalledTimes(1);
    back.mockRestore();
    await waitFor(() => {
      expect(window.history.state).toBeNull();
    });
  });
});

describe("Ask Curio about it", () => {
  const DOMAINS = [
    { id: "books", label: "Books", enabled: true, chat_enabled: true, item_count: 1 },
  ];
  function Asked() {
    const location = useLocation();
    return <output>{`${location.pathname} ${JSON.stringify(location.state)}`}</output>;
  }

  it.each([
    ["/ask/books", "goes back to", 1],
    ["/reading", "opens", 0],
  ])("from %s %s the chat, without a second entry", async (path, _verb, backs) => {
    api({ ...BOOKS, "/domains": DOMAINS });
    renderApp(
      <>
        <BookCard book={book(1)} />
        <Asked />
      </>,
      undefined,
      [path],
    );
    const dialog = await openBook();
    const back = vi.spyOn(window.history, "back");
    await userEvent.click(await within(dialog).findByRole("button", { name: /^Ask Curio/ }));
    expect(await screen.findByText(/^\/ask\/books \{"ask":".*Book 1/)).toBeInTheDocument();
    await gone();
    expect(back).toHaveBeenCalledTimes(backs);
    back.mockRestore();
  });
});

describe("The details dialog's lists and buttons", () => {
  it("reports a list that failed to load as an error, not as empty", async () => {
    api({ "/books/1": book(1), "/cocktails/7": cocktail(7), "/products/3": product(3) });
    renderApp(
      <>
        <BookCard book={book(1)} />
        <CocktailCard cocktail={cocktail(7)} />
        <ProductCard product={product(3)} />
      </>,
    );
    const lists = async (name: string, count: number) => {
      await userEvent.click(screen.getByRole("button", { name }));
      const dialog = await screen.findByRole("dialog");
      await waitFor(() => {
        expect(within(dialog).getAllByText("Could not load this list.")).toHaveLength(count);
      });
      expect(within(dialog).queryByText(/in the catalog\./)).not.toBeInTheDocument();
      await userEvent.click(within(dialog).getByRole("button", { name: "Close" }));
      await gone();
    };
    await lists("View Book 1", 2);
    await lists("View Drink 7", 1);
    await lists("View Piece 3", 1);
  });

  it("loads the list again on Try again", async () => {
    const routes: Record<string, unknown> = { ...BOOKS };
    delete routes["/books/1/similar"];
    api(routes);
    renderApp(<BookCard book={book(1)} />);
    const dialog = await openBook();
    routes["/books/1/similar"] = [];
    await userEvent.click(await within(dialog).findByRole("button", { name: "Try again" }));
    expect(
      await within(dialog).findByText("No similar books found in the catalog."),
    ).toBeInTheDocument();
  });

  it("keeps the focus on Save after saving", async () => {
    api(BOOKS);
    const { stores } = renderApp(<BookCard book={book(1)} />);
    const dialog = await openBook();
    const save = within(dialog).getByRole("button", { name: "Save to reading list" });
    save.focus();
    await userEvent.keyboard("{Enter}");
    const saved = within(dialog).getByRole("button", { name: "On your reading list" });
    expect(saved).toHaveFocus();
    expect(saved).toHaveAttribute("aria-disabled", "true");
    await userEvent.keyboard("{Enter}");
    expect(stores.session.get().readingList).toHaveLength(1);
  });
});
