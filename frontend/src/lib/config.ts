export function apiBase(value: string) {
  const url = new URL(value);
  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname.replace(/\/$/, "") !== "/api/v1"
  ) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL must be a public HTTP(S) URL ending in /api/v1",
    );
  }
  return url.origin + "/api/v1";
}

export const baseUrl = apiBase(
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1",
);
