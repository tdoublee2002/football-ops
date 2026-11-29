import { NextRequest, NextResponse } from "next/server";
import { memberApi } from "@/lib/membership";
export async function GET(req: NextRequest) {
  const binding = req.nextUrl.searchParams.get("binding") ?? "",
    id = req.nextUrl.searchParams.get("id") ?? "";
  const headers = { "Cache-Control": "private, no-store" };
  if (
    !/^[a-f0-9-]{36}$/i.test(binding) ||
    !/^\d{1,16}$/.test(id) ||
    req.cookies.get("football-binding")?.value !== binding
  )
    return new Response(null, { status: 404, headers });
  const res = await memberApi("push/subscriptions/" + binding + "/messages/" + id);
  return res.ok
    ? NextResponse.json(await res.json(), { headers })
    : new Response(null, { status: 404, headers });
}
