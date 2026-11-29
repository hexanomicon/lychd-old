import { describe, expect, it } from "vitest";
import { defaultAppPins, readAppPins } from "./applications";

describe("saved application pins", () => {
  it("keeps surviving pins in their first saved order across catalog changes", () => {
    const saved = ["canvas", "old-a", "riffmaw", "old-b", "old-c", "canvas", "old-d"];
    expect(readAppPins(JSON.stringify(saved))).toEqual(["canvas", "riffmaw"]);
  });

  it("preserves an intentionally empty rail", () => {
    expect(readAppPins("[]")).toEqual([]);
  });

  it.each([null, "{", "{}", '["retired"]', '["canvas", null]'])(
    "restores defaults for unusable storage %j", (raw) => {
      expect(readAppPins(raw)).toEqual(defaultAppPins);
    }
  );
});
