import { hrefFor, readRoute } from "./useRoute.ts";

describe("route in the query string", () => {
  it("round-trips the view and the example", () => {
    expect(readRoute("?view=workspace").view).toBe("workspace");
    expect(readRoute("?example=3")).toEqual({ view: "landing", example: 2 });
    expect(hrefFor({ view: "landing", example: 2 })).toBe("/?example=3");
    expect(hrefFor({ view: "landing", example: 0 })).toBe("/");
  });

  it("falls back to the first example for a bad value", () => {
    for (const bad of ["?example=0", "?example=-2", "?example=x", "?example=1.5"]) {
      expect(readRoute(bad)).toEqual({ view: "landing", example: 0 });
    }
  });
});
