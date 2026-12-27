import { NextResponse, type NextRequest } from "next/server";

// Fast redirect for anonymous visitors. Only FastAPI can validate a session.
export function proxy(request: NextRequest) {
  if (request.nextUrl.pathname.startsWith("/api/")) {
    const h = request.headers,
      size = h.get("content-length") ?? "";
    const valid =
      request.method === "PUT" &&
      /^\/api\/v1\/syllabus-imports\/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\/content$/.test(
        request.nextUrl.pathname,
      );
    if (
      !valid ||
      !/^[0-9]{1,5}$/.test(size) ||
      Number(size) > 65536 ||
      h.has("content-encoding") ||
      h.has("transfer-encoding")
    )
      return NextResponse.json(
        { detail: "Invalid text upload size or encoding." },
        { status: 413, headers: { "Cache-Control": "no-store" } },
      );
    if (
      !/^text\/plain( *; *charset=utf-8)?$/i.test(h.get("content-type") ?? "")
    )
      return NextResponse.json(
        { detail: "Only pasted UTF-8 text is enabled." },
        { status: 415, headers: { "Cache-Control": "no-store" } },
      );
    return NextResponse.next();
  }
  if (!request.cookies.get("sf_session")?.value) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}
export const config = {
  matcher: [
    "/api/v1/syllabus-imports/:id/content",
    "/account/:path*",
    "/workspace/:path*",
    "/schedule/:path*",
    "/courses/:path*",
    "/assignments/:path*",
    "/availability/:path*",
  ],
};
