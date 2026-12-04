import { afterEach, describe, expect, it, vi } from "vitest";
import { request } from "./api";

afterEach(() => vi.unstubAllGlobals());
describe("API outage recovery", () => {
  it("handles hosting HTML errors without exposing markup", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response("<html>proxy error</html>", { status: 502 }),
        ),
    );
    await expect(request("/research/availability")).rejects.toMatchObject({
      status: 502,
      message: expect.stringContaining("starting up"),
    });
  });
  it("bounds network failures with a recovery message", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new DOMException("Aborted", "TimeoutError")),
    );
    await expect(
      request("/research/availability", "GET", undefined, 12000),
    ).rejects.toMatchObject({
      status: 503,
      message: expect.stringContaining("try again"),
    });
  });
  it("redirects an expired research session to login", async () => {
    const replace = vi.fn();
    vi.stubGlobal("window", {
      location: { origin: "http://localhost:3000", replace },
    });
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json({ detail: "Sign in again" }, { status: 401 }),
        ),
    );
    await expect(request("/research/availability")).rejects.toMatchObject({
      status: 401,
    });
    expect(replace).toHaveBeenCalledWith("http://localhost:3000/login");
  });
});
