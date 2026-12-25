import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { createAppStores } from "../../state/stores";
import { book, cocktail, product } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { BookSearchPage } from "../books/BookSearchPage";
import { CocktailSearchPage } from "../cocktails/CocktailSearchPage";
import { PantryPage } from "../cocktails/PantryPage";
import { DiscoverPage } from "../fashion/DiscoverPage";

afterEach(() => {
  vi.unstubAllGlobals();
});

type Call = { url: string; init?: RequestInit };

/** A fetch stub answering by path; every call is recorded. */
function api(routes: Record<string, unknown>) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      calls.push({ url, init });
      const path = url.split("?")[0] ?? url;
      if (path.endsWith("/image") && !init?.method) {
        // jsdom's FormData takes only jsdom's Blob, so the photo is one.
        const photo = new Blob(["jpeg"], { type: "image/jpeg" });
        return Promise.resolve({ ok: true, blob: () => Promise.resolve(photo) });
      }
      if (!(path in routes)) return Promise.resolve(new Response("{}", { status: 404 }));
      return Promise.resolve(Response.json(routes[path]));
    }),
  );
  return calls;
}

describe("Cocktail search", () => {
  it("sends the filters as the request body and shows the matches", async () => {
    const calls = api({
      "/health": { cocktail_count: 425 },
      "/cocktails/ingredients": ["Gin", "Lime", "Mint"],
      "/cocktails/categories": ["Cocktail", "Shot"],
      "/cocktails/search": [
        { cocktail: cocktail(7, { name: "Mojito" }), score: 1, reasons: ["Contains lime"] },
      ],
    });
    renderApp(<CocktailSearchPage />);
    expect(await screen.findByText(/Search 425 recipes/)).toBeInTheDocument();
    const box = screen.getByRole("combobox", { name: "Must include" });
    await userEvent.type(box, "lim{Enter}{Escape}");
    await userEvent.click(screen.getByRole("radio", { name: "Alcohol-free" }));
    await userEvent.selectOptions(screen.getByLabelText("Category"), "Cocktail");
    await userEvent.type(screen.getByLabelText("Describe a drink"), "minty{Enter}");

    const results = await screen.findByRole("region", { name: "Matching drinks" });
    expect(await within(results).findByText("Mojito")).toBeInTheDocument();
    expect(within(results).getByText("Contains lime")).toBeInTheDocument();
    const searches = calls.filter((c) => c.url === "/cocktails/search");
    expect(JSON.parse(searches[searches.length - 1]?.init?.body as string)).toEqual({
      query: "minty",
      ingredients: ["Lime"],
      alcohol: "non_alcoholic",
      category: "Cocktail",
      exclude_ingredients: [],
      top_k: 12,
    });
  });
});

const hits = (count: number) =>
  Array.from({ length: count }, (_, i) => ({ cocktail: cocktail(i + 1), score: 1, reasons: [] }));

/** The results' own live region (the skeleton and the empty state are others). */
const announced = () =>
  screen.getAllByRole("status").find((node) => node.tagName === "P")?.textContent;

async function search(text: string) {
  await userEvent.clear(screen.getByLabelText(/^Describe a/));
  await userEvent.type(screen.getByLabelText(/^Describe a/), `${text}{Enter}`);
}

describe("Results", () => {
  it("announces the count from a live region that was there before the search", async () => {
    api({ "/cocktails/search": hits(3) });
    renderApp(<CocktailSearchPage />);
    const region = screen.getAllByRole("status").find((node) => node.tagName === "P");
    expect(region).toBeEmptyDOMElement();
    await search("gin");
    await waitFor(() => {
      expect(region).toHaveTextContent("3 drinks");
    });
    expect(region).toBeInTheDocument();
  });

  it("announces that nothing was found", async () => {
    api({ "/cocktails/search": [] });
    renderApp(<CocktailSearchPage />);
    await search("margarta");
    await waitFor(() => {
      expect(announced()).toBe("No drinks found.");
    });
  });

  it("says Top N when the list is as long as the search asked for", async () => {
    api({ "/cocktails/search": hits(12) });
    renderApp(<CocktailSearchPage />);
    await search("gin");
    const results = await screen.findByRole("region", { name: "Matching drinks" });
    expect(await within(results).findByText("Top 12 drinks")).toBeInTheDocument();
  });
});

describe("Empty searches", () => {
  it("suggests checking the spelling when only text was searched", async () => {
    api({ "/cocktails/search": [], "/books/search": [] });
    const { unmount } = renderApp(<CocktailSearchPage />);
    await search("margarta");
    expect(await screen.findByText(/No drink matches “margarta”\. Check the/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: "Alcoholic" }));
    expect(await screen.findByText(/Try fewer filters/)).toBeInTheDocument();
    unmount();
    renderApp(<BookSearchPage />);
    await search("hary poter");
    expect(await screen.findByText(/No book matches “hary poter”\. Check/)).toBeInTheDocument();
  });

  it("names the remembered alcohol-free taste as the cause", async () => {
    api({ "/cocktails/search": [] });
    const stores = createAppStores(localStorage, sessionStorage);
    stores.session.set((s) => ({
      ...s,
      cocktailPreferences: { ...s.cocktailPreferences, alcohol_free: true },
    }));
    renderApp(<CocktailSearchPage />, stores);
    await userEvent.click(screen.getByRole("button", { name: "Margarita" }));
    expect(
      await screen.findByText(/^No alcohol-free drink matches\. Curio remembers these tastes/),
    ).toBeInTheDocument();
  });

  it("says the catalog is searched in English when it cannot read the text", async () => {
    api({ "/cocktails/search": [], "/books/search": [] });
    const { unmount } = renderApp(<CocktailSearchPage />);
    await search("мохито");
    expect(await screen.findByText(/searched in English/)).toBeInTheDocument();
    unmount();
    renderApp(<BookSearchPage />);
    await search("百年の孤独");
    expect(await screen.findByText(/searched in English/)).toBeInTheDocument();
  });
});

describe("Text the search cannot read", () => {
  it("shows the English-only message instead of results, whatever the filters", async () => {
    const calls = api({
      "/cocktails/search": hits(12),
      "/books/search": [{ book: book(1), score: 1, reasons: [] }],
      "/books/genres": ["Fantasy"],
    });
    const { unmount } = renderApp(<CocktailSearchPage />);
    await userEvent.click(screen.getByRole("radio", { name: "Alcohol-free" }));
    expect(await screen.findByText("Drink 1")).toBeInTheDocument();
    await search("мохито");
    expect(await screen.findByText(/searched in English/)).toBeInTheDocument();
    expect(screen.queryByText("Drink 1")).toBeNull();
    expect(announced()).toBe("No drinks found.");
    await search("007");
    expect(await screen.findByText("Drink 1")).toBeInTheDocument();
    unmount();
    renderApp(<BookSearchPage />);
    await search("百年の孤独");
    await userEvent.type(screen.getByRole("combobox", { name: "Genres" }), "fan{Enter}{Escape}");
    expect(await screen.findByText(/searched in English/)).toBeInTheDocument();
    expect(calls.some((c) => c.url === "/books/search")).toBe(false);
    // Blank text with a filter is a browse.
    await userEvent.clear(screen.getByLabelText("Describe a book"));
    await userEvent.type(screen.getByLabelText("Describe a book"), "  {Enter}");
    expect(await screen.findByText("Book 1")).toBeInTheDocument();
  });
});

describe("Remembered avoided ingredients", () => {
  const avoiding = (...names: string[]) => {
    const stores = createAppStores(localStorage, sessionStorage);
    stores.session.set((s) => ({
      ...s,
      cocktailPreferences: { ...s.cocktailPreferences, avoided_ingredients: names },
    }));
    return stores;
  };

  it("are the reason given when nothing matches", async () => {
    api({ "/cocktails/search": [] });
    renderApp(<CocktailSearchPage />, avoiding("rum"));
    await search("rum");
    expect(
      await screen.findByText("No drink without rum matches. Curio remembers that you avoid rum."),
    ).toBeInTheDocument();
  });

  it.each([
    ["Ingredients you have", <PantryPage key="pantry" />],
    ["Must include", <CocktailSearchPage key="search" />],
  ])("are not listed once picked under %s", async (label, page) => {
    api({ "/cocktails/ingredients": ["Gin", "Lime Juice"], "/cocktails/categories": [] });
    renderApp(page, avoiding("lime juice", "egg white"));
    expect(screen.getByTestId("tastes-note")).toHaveTextContent("no lime juice, egg white.");
    await userEvent.type(screen.getByRole("combobox", { name: label }), "lime{Enter}{Escape}");
    await waitFor(() => {
      expect(screen.getByTestId("tastes-note")).toHaveTextContent("apply: no egg white.");
    });
  });
});

describe("Option lists that fail to load", () => {
  it("shows the error with a retry instead of 'No matches'", async () => {
    const routes: Record<string, unknown> = {};
    api(routes);
    renderApp(<PantryPage />);
    const alert = await screen.findByRole("alert");
    await userEvent.type(screen.getByRole("combobox"), "gin");
    expect(screen.queryByText(/No matches for/)).not.toBeInTheDocument();
    routes["/cocktails/ingredients"] = ["Gin"];
    await userEvent.click(within(alert).getByRole("button", { name: "Try again" }));
    await waitFor(() => {
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    });
    await userEvent.type(screen.getByRole("combobox"), "gin");
    expect(await screen.findByRole("option", { name: "Gin" })).toBeInTheDocument();
  });
});

describe("Photo search", () => {
  it("uploads an example photo as multipart form data", async () => {
    const calls = api({
      "/sections": ["Ladieswear"],
      "/search/examples": [
        { photo_id: 714582004, name: "Totem (1)", product_type: "Sweater", colour: "Grey" },
      ],
      "/search/image": [{ product: product(3, { display_name: "Grey Jumper" }), score: 0.9 }],
    });
    renderApp(<DiscoverPage />);
    await userEvent.click(screen.getByRole("radio", { name: "Photo" }));
    await userEvent.click(await screen.findByRole("button", { name: /Sweater/ }));

    expect(await screen.findByText("Grey Jumper")).toBeInTheDocument();
    const upload = calls.find((c) => c.url.startsWith("/search/image"));
    expect(upload?.url).toBe("/search/image?top_k=9");
    expect(upload?.init?.method).toBe("POST");
    const file = (upload?.init?.body as FormData).get("file") as File;
    expect(file.name).toBe("714582004.jpg");
    expect(calls.some((c) => c.url === "/search/examples/714582004/image")).toBe(true);
  });

  it("refuses a file that is not a photo before uploading it", async () => {
    const calls = api({ "/sections": [], "/search/examples": [] });
    renderApp(<DiscoverPage />);
    await userEvent.click(screen.getByRole("radio", { name: "Photo" }));
    const input = screen.getByLabelText("Upload a photo of a garment");
    await userEvent.upload(input, new File(["%PDF"], "notes.pdf", { type: "application/pdf" }), {
      applyAccept: false,
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("Choose a PNG or JPEG photo.");
    await waitFor(() => {
      expect(calls.some((c) => c.url.startsWith("/search/image"))).toBe(false);
    });
  });
});
