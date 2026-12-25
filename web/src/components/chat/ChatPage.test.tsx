import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { createAppStores } from "../../state/stores";
import { product, proposal, step } from "../../test/fixtures";
import { renderApp } from "../../test/render";
import { ChatPage } from "./ChatPage";

const DOMAINS = [
  { id: "fashion", label: "Fashion", enabled: true, chat_enabled: true, item_count: 3 },
];

function ndjson(...events: unknown[]): Response {
  return new Response(events.map((e) => JSON.stringify(e)).join("\n") + "\n", {
    headers: { "content-type": "application/x-ndjson" },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ChatPage", () => {
  it("streams a turn, then approves a narrowed proposal and applies the effect", async () => {
    const pieces = [product(1), product(2)];
    const action = proposal("SaveToShortlist", { product_ids: [1, 2] }, { products: pieces });
    const bodies: Record<string, unknown>[] = [];
    const replies = [
      ndjson(
        { type: "step", step: step({ kind: "plan", name: "Understand request" }) },
        {
          type: "reply",
          reply: {
            text: "I'd like to save these pieces.",
            domain: "fashion",
            status: "needs_approval",
            intent: { query: "save" },
            products: pieces,
            steps: [step({ kind: "approval", name: "SaveToShortlist", status: "pending" })],
            pending_action: action,
          },
        },
      ),
      ndjson({
        type: "reply",
        reply: {
          text: "Done: it is saved.",
          domain: "fashion",
          status: "complete",
          intent: { query: "save" },
          applied: [{ kind: "shortlist", product_ids: [2] }],
          grounding: { status: "verified", checked: 1, issues: [], counts: { price: 1 } },
        },
      }),
    ];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) => {
        if (url === "/chat/stream") {
          bodies.push(JSON.parse(init?.body as string) as Record<string, unknown>);
          return Promise.resolve(replies.shift());
        }
        const body =
          url === "/domains"
            ? DOMAINS
            : url === "/products/2"
              ? product(2)
              : url.startsWith("/demo")
                ? []
                : {};
        return Promise.resolve(new Response(JSON.stringify(body)));
      }),
    );
    const { stores } = renderApp(<ChatPage domain="fashion" />);
    const box = await screen.findByLabelText("Message Curio");
    await userEvent.type(box, "Save the first two{Enter}");
    const drawer = await screen.findByTestId("approval-drawer");
    expect(bodies[0]).toMatchObject({ message: "Save the first two", history: [] });
    // The tab's session id goes with every turn; the proposal is signed over it.
    expect(bodies[0]?.session_id).toBe(stores.chatSession);
    expect(stores.chatSession).toMatch(/^[0-9a-f]{32}$/);
    await userEvent.click(within(drawer).getByRole("checkbox", { name: "Piece 1 · €19.99" }));
    await userEvent.click(within(drawer).getByRole("button", { name: "Approve" }));
    await screen.findByText("Done: it is saved.");
    expect(bodies[1]).toMatchObject({
      decision: { action, approved: true, edited_args: { product_ids: [2] } },
      history: [
        { role: "user", content: "Save the first two" },
        { role: "assistant", content: "I'd like to save these pieces.", product_ids: [1, 2] },
      ],
    });
    expect(bodies[1]).not.toHaveProperty("message");
    expect(bodies[1]?.session_id).toBe(stores.chatSession);
    await waitFor(() => {
      expect(stores.session.get().shortlist.map((p) => p.product_id)).toEqual([2]);
    });
    expect(screen.getByText("Approved without: Piece 1.")).toBeInTheDocument();
    expect(screen.getByTestId("grounding-badge")).toHaveTextContent(
      "Checked 1 price against the catalog",
    );
  });

  it("after a lost decision reply and a 409, offers only to ask again", async () => {
    const pieces = [product(1), product(2)];
    const action = proposal("SaveToShortlist", { product_ids: [1, 2] }, { products: pieces });
    const proposing = () =>
      ndjson({
        type: "reply",
        reply: {
          text: "I'd like to save these pieces.",
          domain: "fashion",
          status: "needs_approval",
          intent: { query: "save" },
          products: pieces,
          steps: [step({ kind: "approval", name: "SaveToShortlist", status: "pending" })],
          pending_action: action,
        },
      });
    const bodies: Record<string, unknown>[] = [];
    const replies: (() => Promise<Response>)[] = [
      () => Promise.resolve(proposing()),
      // The server applied the decision, but the connection dropped before the reply.
      () => Promise.reject(new TypeError("Failed to fetch")),
      // Deciding again: the proposal was already answered.
      () =>
        Promise.resolve(
          ndjson({
            type: "error",
            status: 409,
            detail: "This proposal was already answered. Please ask again.",
          }),
        ),
      () => Promise.resolve(proposing()),
    ];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) => {
        if (url === "/chat/stream") {
          bodies.push(JSON.parse(init?.body as string) as Record<string, unknown>);
          const next = replies.shift();
          return next ? next() : Promise.reject(new Error("no more replies"));
        }
        const body = url === "/domains" ? DOMAINS : url.startsWith("/demo") ? [] : {};
        return Promise.resolve(new Response(JSON.stringify(body)));
      }),
    );
    renderApp(<ChatPage domain="fashion" />);
    const box = await screen.findByLabelText("Message Curio");
    await userEvent.type(box, "Save the first two{Enter}");
    const drawer = await screen.findByTestId("approval-drawer");

    await userEvent.click(within(drawer).getByRole("button", { name: "Approve" }));
    // A lost reply: the decision may already have been applied.
    expect(await within(drawer).findByRole("alert")).toHaveTextContent(
      "may already have been applied",
    );
    expect(within(drawer).getByRole("button", { name: "Approve" })).toBeEnabled();

    await userEvent.click(within(drawer).getByRole("button", { name: "Approve" }));
    expect(await within(drawer).findByRole("alert")).toHaveTextContent(
      "This proposal was already answered. Please ask again.",
    );
    // Stale: no Approve or Decline that can only fail again, just "Ask again".
    expect(within(drawer).queryByRole("button", { name: "Approve" })).toBeNull();
    expect(within(drawer).queryByRole("button", { name: "Decline" })).toBeNull();
    for (const box of within(drawer).getAllByRole("checkbox")) expect(box).toBeDisabled();

    await userEvent.click(within(drawer).getByRole("button", { name: "Ask again" }));
    await waitFor(() => {
      expect(bodies).toHaveLength(4);
    });
    expect(bodies[3]).toMatchObject({ message: "Save the first two" });
    expect(bodies[3]).not.toHaveProperty("decision");
    // The new turn proposes afresh; the old proposal is no longer pending.
    expect(await screen.findByText("No longer pending.")).toBeInTheDocument();
    const fresh = await screen.findByTestId("approval-drawer");
    expect(within(fresh).getByRole("button", { name: "Approve" })).toBeEnabled();
  });

  /** Serve the chat with replies the test sends itself, one per request. */
  function serveLater() {
    const bodies: Record<string, unknown>[] = [];
    const answers: ((response: Response) => void)[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) => {
        if (url === "/chat/stream") {
          bodies.push(JSON.parse(init?.body as string) as Record<string, unknown>);
          return new Promise<Response>((resolve) => answers.push(resolve));
        }
        if (url === "/chat/feedback") return Promise.reject(new TypeError("Failed to fetch"));
        const body = url === "/domains" ? DOMAINS : url.startsWith("/demo") ? [] : {};
        return Promise.resolve(new Response(JSON.stringify(body)));
      }),
    );
    const answer = (index: number, text: string, extra: Record<string, unknown> = {}) =>
      act(async () => {
        answers[index]?.(
          ndjson({
            type: "reply",
            reply: { text, domain: "fashion", status: "complete", intent: { query: "" }, ...extra },
          }),
        );
        await new Promise((done) => setTimeout(done, 0));
      });
    return { bodies, answers, answer };
  }

  it("cancels a running turn on New conversation, also after leaving the page", async () => {
    const { answers, answer } = serveLater();
    const { stores, unmount } = renderApp(<ChatPage domain="fashion" />);
    await userEvent.type(await screen.findByLabelText("Message Curio"), "First{Enter}");
    await answer(0, "The first answer.");
    await userEvent.type(screen.getByLabelText("Message Curio"), "Second{Enter}");
    expect(answers).toHaveLength(2);
    unmount();
    renderApp(<ChatPage domain="fashion" />, stores);
    await userEvent.click(await screen.findByRole("button", { name: "New conversation" }));
    await answer(1, "Too late.", { outfit: { slots: [], state: { occasion: "x", pieces: [] } } });
    expect(stores.chats.get().fashion.entries).toEqual([]);
    expect(stores.session.get().outfit).toBeNull();
    expect(screen.queryByText("Too late.")).toBeNull();
  });

  it("sends a hand-off once the running answer is done", async () => {
    const { bodies, answer } = serveLater();
    const stores = createAppStores(localStorage, sessionStorage);
    const { unmount } = renderApp(<ChatPage domain="fashion" />, stores);
    await userEvent.type(await screen.findByLabelText("Message Curio"), "First{Enter}");
    unmount();
    renderApp(<ChatPage domain="fashion" />, stores, [
      { pathname: "/ask/fashion", state: { ask: "Tell me about Piece 1" } },
    ]);
    await screen.findByLabelText("Message Curio");
    expect(bodies).toHaveLength(1);
    await answer(0, "The first answer.");
    await waitFor(() => {
      expect(bodies).toHaveLength(2);
    });
    expect(bodies[1]).toMatchObject({ message: "Tell me about Piece 1" });
    await answer(1, "It is a piece.");
    expect(bodies).toHaveLength(2);
  });

  it("offers an interrupted message again after a reload, and keeps the draft", async () => {
    serveLater();
    const { unmount } = renderApp(<ChatPage domain="fashion" />);
    const box = await screen.findByLabelText("Message Curio");
    await userEvent.type(box, "Black trousers{Enter}");
    await userEvent.type(box, "and a belt");
    unmount();
    renderApp(<ChatPage domain="fashion" />);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Black trousers");
    expect(alert).toHaveTextContent("This was interrupted before Curio answered.");
    expect(within(alert).getByRole("button", { name: "Send again" })).toBeInTheDocument();
    expect(screen.getByLabelText("Message Curio")).toHaveValue("and a belt");
  });

  it("says a message was interrupted when leaving the page cancelled it", async () => {
    let fail: (error: Error) => void = () => undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        url === "/chat/stream"
          ? new Promise<Response>((_, reject) => (fail = reject))
          : Promise.resolve(Response.json(url === "/domains" ? DOMAINS : [])),
      ),
    );
    const { stores } = renderApp(<ChatPage domain="fashion" />);
    await userEvent.type(await screen.findByLabelText("Message Curio"), "Black trousers{Enter}");
    // The browser's order on a reload: the page goes, then its request fails.
    window.dispatchEvent(new Event("pagehide"));
    act(() => {
      fail(new TypeError("Failed to fetch"));
    });
    await waitFor(() => {
      expect(stores.chats.get().fashion.failed).toEqual({
        message: "Black trousers",
        error: "This was interrupted before Curio answered.",
      });
    });
  });

  it("offers New conversation during the first answer and after it failed", async () => {
    const { answers } = serveLater();
    const { stores } = renderApp(<ChatPage domain="fashion" />);
    const box = await screen.findByLabelText("Message Curio");
    expect(screen.queryByRole("button", { name: "New conversation" })).toBeNull();
    await userEvent.type(box, "First{Enter}");
    await userEvent.click(screen.getByRole("button", { name: "New conversation" }));
    expect(stores.chats.get().fashion.running).toBeNull();
    await userEvent.type(box, "Second{Enter}");
    await act(async () => {
      answers[1]?.(new Response("{}", { status: 500 }));
      await Promise.resolve();
    });
    await screen.findByRole("button", { name: "Send again" });
    await userEvent.click(screen.getByRole("button", { name: "New conversation" }));
    expect(stores.chats.get().fashion.failed).toBeNull();
  });

  it("shows a waiting hand-off, and never sends it over a failed message", async () => {
    const { bodies, answers, answer } = serveLater();
    const stores = createAppStores(localStorage, sessionStorage);
    const { unmount } = renderApp(<ChatPage domain="fashion" />, stores);
    await userEvent.type(await screen.findByLabelText("Message Curio"), "First{Enter}");
    unmount();
    renderApp(<ChatPage domain="fashion" />, stores, [
      { pathname: "/ask/fashion", state: { ask: "Tell me about Piece 1" } },
    ]);
    expect(
      await screen.findByText("Curio will answer “Tell me about Piece 1” next."),
    ).toBeInTheDocument();
    await act(async () => {
      answers[0]?.(new Response("{}", { status: 500 }));
      await Promise.resolve();
    });
    const again = await screen.findByRole("button", { name: "Send again" });
    expect(screen.getByText(/^Send again or start a new conversation/)).toBeInTheDocument();
    expect(bodies).toHaveLength(1);
    await userEvent.click(again);
    expect(bodies[1]).toMatchObject({ message: "First" });
    await answer(1, "The first answer.");
    await waitFor(() => {
      expect(bodies[2]).toMatchObject({ message: "Tell me about Piece 1" });
    });
    expect(screen.queryByText(/will answer/)).toBeNull();
  });

  it("says when a rating was not sent", async () => {
    const { answer } = serveLater();
    renderApp(<ChatPage domain="fashion" />);
    await userEvent.type(await screen.findByLabelText("Message Curio"), "First{Enter}");
    await answer(0, "The first answer.", { steps: [step()] });
    await userEvent.click(screen.getByRole("button", { name: "Helpful" }));
    expect(
      await screen.findByText("Your rating was not sent. Please try again."),
    ).toBeInTheDocument();
  });
});
