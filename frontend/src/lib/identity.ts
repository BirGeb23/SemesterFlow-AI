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
  body?: object,
): Promise<Response> {
  const headers = new Headers();
  if (method !== "GET") {
    const csrf = await (await api("auth/csrf")).json();
    headers.set("X-CSRF-Token", csrf.csrf);
    headers.set("Content-Type", "application/json");
  }
  const res: Response = await fetch("/api/v1/" + path, {
    method,
    headers,
    credentials: "same-origin",
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(15000),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new ApiFailure(res.status);
  return res;
}
