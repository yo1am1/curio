import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { book } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { SessionPanel } from "./SessionPanel";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SessionPanel", () => {
  it("links an evening's saved counts to the served lists", async () => {
    const domains = [
      { id: "fashion", label: "Fashion", enabled: false },
      { id: "cocktails", label: "Cocktails", enabled: true },
      { id: "books", label: "Books", enabled: true },
      { id: "evening", label: "Evening", enabled: true },
    ];
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(new Response(JSON.stringify(domains)))),
    );
    const { stores } = renderApp(<SessionPanel domain="evening" onAsk={() => undefined} />);
    stores.session.set((s) => ({ ...s, readingList: [book(5)] }));
    expect(await screen.findByRole("link", { name: "1 saved: open Books" })).toHaveAttribute(
      "href",
      "/reading",
    );
    expect(screen.getByRole("link", { name: "0 saved: open Cocktails" })).toHaveAttribute(
      "href",
      "/drinks",
    );
    // Fashion is not served here, so its pages do not open.
    expect(screen.getAllByRole("link")).toHaveLength(2);
  });
});
