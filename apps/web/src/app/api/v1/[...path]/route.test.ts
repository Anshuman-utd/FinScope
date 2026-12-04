import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { GET } from "./route";

afterEach(() => vi.unstubAllGlobals());
const context = {
  params: Promise.resolve({ path: ["research", "availability"] }),
};
describe("restricted availability BFF", () => {
  it("forwards the session cookie and preserves backend authentication", async () => {
    const upstream = vi
      .fn()
      .mockResolvedValue(
        Response.json({ detail: "Not authenticated" }, { status: 401 }),
      );
    vi.stubGlobal("fetch", upstream);
    const response = await GET(
      new NextRequest("http://localhost:3000/api/v1/research/availability", {
        headers: { Cookie: "finscope_session=test-only" },
      }),
      context,
    );
    expect(response.status).toBe(401);
    const [url, options] = upstream.mock.calls[0];
    expect(url).toMatch(/\/api\/v1\/research\/availability$/);
    expect(options.headers.get("Cookie")).toBe("finscope_session=test-only");
    expect(options.cache).toBe("no-store");
  });
  it("returns an outage instead of an invented online status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("connection refused")),
    );
    const response = await GET(
      new NextRequest("http://localhost:3000/api/v1/research/availability"),
      context,
    );
    expect(response.status).toBe(503);
    expect(await response.json()).toEqual({
      detail: expect.stringContaining("unavailable"),
    });
  });
  it("keeps arbitrary proxy destinations blocked", async () => {
    const upstream = vi.fn();
    vi.stubGlobal("fetch", upstream);
    const response = await GET(
      new NextRequest("http://localhost:3000/api/v1/private/availability"),
      { params: Promise.resolve({ path: ["private", "availability"] }) },
    );
    expect(response.status).toBe(404);
    expect(upstream).not.toHaveBeenCalled();
  });
});
