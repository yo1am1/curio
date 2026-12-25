import { describe, expect, it } from "vitest";

import { repeatLimitation } from "./quality";

describe("repeatLimitation", () => {
  it("states the stored counts as a sentence", () => {
    expect(
      repeatLimitation({
        repeat_purchase_limitation: {
          description: "Long protocol text.",
          full_holdout_unique_user_items: 2500,
          novel_holdout_unique_user_items: 2100,
        },
      }),
    ).toBe(
      "Of the 2,500 items customers bought in the holdout, 400 were repeat purchases, which strategies that show only new items cannot match.",
    );
  });

  it("falls back to the stored description, or says nothing", () => {
    expect(repeatLimitation({ repeat_purchase_limitation: { description: "d" } })).toBe("d");
    expect(repeatLimitation({})).toBeNull();
  });
});
