import { baseUrl } from "../config";

export type CheckResult = "connected" | "offline" | "invalid" | "timeout";

export async function checkHealth(signal: AbortSignal): Promise<CheckResult> {
  const timeout = AbortSignal.timeout(5000);
  try {
    const response = await fetch(baseUrl + "/health", {
      signal: AbortSignal.any([signal, timeout]),
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
    });
    if (response.status !== 200) return "offline";
    if (!response.headers.get("content-type")?.startsWith("application/json"))
      return "invalid";
    const data: unknown = await response.json();
    return data &&
      typeof data === "object" &&
      "status" in data &&
      data.status === "ok" &&
      "service" in data &&
      data.service === "semesterflow-api"
      ? "connected"
      : "invalid";
  } catch (error) {
    if (timeout.aborted) return "timeout";
    return error instanceof SyntaxError ? "invalid" : "offline";
  }
}
