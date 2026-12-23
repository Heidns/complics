import { renderHook, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useServer } from "./useServer.ts";

afterEach(() => vi.unstubAllGlobals());

it("becomes ready when ad blockers block /health", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) =>
      url.endsWith("/health")
        ? Promise.reject(new TypeError("Failed to fetch"))
        : Promise.resolve(Response.json({ version: "t" })),
    ),
  );
  const { result } = renderHook(() => useServer());
  await waitFor(() => expect(result.current).toBe("ready"));
});
