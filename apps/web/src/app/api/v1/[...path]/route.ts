import { NextRequest } from "next/server";

const allowedRoots = new Set(["auth", "companies", "watchlist", "health"]);
async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  if (
    !allowedRoots.has(path[0]) ||
    path.some((p) => !/^[a-zA-Z0-9_.-]+$/.test(p) || p === "..")
  ) {
    return Response.json({ detail: "Not found" }, { status: 404 });
  }
  const origin = process.env.WEB_ORIGIN || "http://localhost:3000";
  const mutation = !["GET", "HEAD"].includes(request.method);
  if (
    mutation &&
    (request.headers.get("origin") !== origin ||
      request.headers.get("x-finscope-request") !== "1")
  ) {
    return Response.json(
      { detail: "Request origin verification failed" },
      { status: 403 },
    );
  }
  const headers = new Headers({ "Content-Type": "application/json" });
  if (request.headers.get("cookie"))
    headers.set("Cookie", request.headers.get("cookie")!);
  if (mutation) {
    headers.set("Origin", origin);
    headers.set("X-FinScope-Request", "1");
  }
  try {
    const upstream = await fetch(
      `${process.env.API_INTERNAL_URL || "http://127.0.0.1:8000"}/api/v1/${path.join("/")}${request.nextUrl.search}`,
      {
        method: request.method,
        headers,
        body: mutation ? await request.text() : undefined,
        cache: "no-store",
        redirect: "manual",
        signal: AbortSignal.timeout(120000),
      },
    );
    const output = new Headers({
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
    });
    for (const cookie of upstream.headers.getSetCookie())
      output.append("Set-Cookie", cookie);
    const retry = upstream.headers.get("retry-after");
    if (retry) output.set("Retry-After", retry);
    return new Response(await upstream.text(), {
      status: upstream.status,
      headers: output,
    });
  } catch {
    return Response.json(
      {
        detail: "The financial data service is unavailable. Please try again.",
      },
      { status: 503 },
    );
  }
}
export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const DELETE = proxy;
