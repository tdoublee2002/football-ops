import { NextRequest, NextResponse } from "next/server";
import { authClient } from "@/lib/supabase";

export async function GET(request: NextRequest) {
  const code = request.nextUrl.searchParams.get("code");
  const ok = code && !(await (await authClient(true)).auth.exchangeCodeForSession(code)).error;
  return NextResponse.redirect(
    new URL(ok ? "/" : "/?error=login", process.env.NEXT_PUBLIC_SITE_URL!),
    { headers: { "Cache-Control": "private, no-store" } },
  );
}
