import "server-only";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { User } from "@/types/api";
export async function requireUser(): Promise<User> {
  const jar = await cookies();
  const token = jar.get("finscope_session");
  if (!token) redirect("/login");
  let response: Response;
  try {
    response = await fetch(
      `${process.env.API_INTERNAL_URL || "http://127.0.0.1:8000"}/api/v1/auth/me`,
      {
        headers: { Cookie: `finscope_session=${token.value}` },
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      },
    );
  } catch {
    throw new Error(
      "The account service is unavailable. Please try again shortly.",
    );
  }
  if (response.status === 401) redirect("/login");
  if (!response.ok)
    throw new Error(
      "The account service is unavailable. Please try again shortly.",
    );
  return response.json() as Promise<User>;
}
