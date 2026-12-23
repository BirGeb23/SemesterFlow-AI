import { NextResponse, type NextRequest } from "next/server";

// Fast redirect for anonymous visitors. Only FastAPI can validate a session.
export function proxy(request: NextRequest) {
  if (!request.cookies.get("sf_session")?.value) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}
export const config = {
  matcher: [
    "/account/:path*",
    "/workspace/:path*",
    "/schedule/:path*",
    "/courses/:path*",
    "/assignments/:path*",
    "/availability/:path*",
  ],
};
