import type {
  Company,
  Filings,
  Financials,
  SearchResult,
  User,
} from "@/types/api";
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
export async function request<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-FinScope-Request": "1" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/"))
      window.location.replace(
        new URL("/login", window.location.origin).toString(),
      );
    throw new ApiError(
      Array.isArray(data.errors)
        ? data.errors.map((e: { message: string }) => e.message).join(". ")
        : typeof data.detail === "string"
          ? data.detail
          : "Something went wrong. Please try again.",
      response.status,
    );
  }
  return data as T;
}
export const api = {
  me: () => request<User>("/auth/me"),
  login: (body: { email: string; password: string }) =>
    request<User>("/auth/login", "POST", body),
  register: (body: { name: string; email: string; password: string }) =>
    request<User>("/auth/register", "POST", body),
  logout: () => request("/auth/logout", "POST"),
  search: (q: string, offset = 0) =>
    request<SearchResult>(
      `/companies/search?q=${encodeURIComponent(q)}&offset=${offset}&limit=20`,
    ),
  company: (ticker: string) =>
    request<Company>(`/companies/${encodeURIComponent(ticker)}`),
  financials: (ticker: string) =>
    request<Financials>(`/companies/${encodeURIComponent(ticker)}/financials`),
  filings: (ticker: string, offset = 0) =>
    request<Filings>(
      `/companies/${encodeURIComponent(ticker)}/filings?offset=${offset}&limit=20`,
    ),
  watchlist: () => request<Company[]>("/watchlist"),
  save: (id: string) => request(`/watchlist/${id}`, "PUT"),
  remove: (id: string) => request(`/watchlist/${id}`, "DELETE"),
};
