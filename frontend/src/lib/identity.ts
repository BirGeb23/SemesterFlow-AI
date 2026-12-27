export class ApiFailure extends Error {
  constructor(public status: number) {
    super(
      status === 429
        ? "Too many attempts. Try again in a minute."
        : status === 401
          ? "Unable to verify your details. Please sign in again."
          : status === 422
            ? "Check the values and try again."
            : status === 403
              ? "Refresh the page and confirm again."
              : "Account service unavailable. Check the local services and try again.",
    );
  }
}
export function message(error: unknown) {
  return error instanceof ApiFailure
    ? error.message
    : "Could not reach the local service. Please try again.";
}
export async function api(
  path: string,
  method = "GET",
  body?: object | string,
  key?: string,
): Promise<Response> {
  const headers = new Headers();
  if (key) headers.set("Idempotency-Key", key);
  if (method !== "GET") {
    const csrf = await (await api("auth/csrf")).json();
    headers.set("X-CSRF-Token", csrf.csrf);
    headers.set(
      "Content-Type",
      typeof body === "string"
        ? "text/plain;charset=utf-8"
        : "application/json",
    );
  }
  const res: Response = await fetch("/api/v1/" + path, {
    method,
    headers,
    credentials: "same-origin",
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(15000),
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
  if (!res.ok) {
    const failure = new ApiFailure(res.status);
    if (
      [409, 410, 413, 415, 422].includes(res.status) &&
      !/^(me|auth)/.test(path)
    ) {
      const error = await res.json().catch(() => null);
      if (typeof error?.detail === "string") failure.message = error.detail;
    }
    if (res.status === 404)
      failure.message = "Record unavailable. Reload to see the latest changes.";
    throw failure;
  }
  return res;
}
