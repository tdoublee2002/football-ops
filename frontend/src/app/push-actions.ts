"use server";
import { cookies } from "next/headers";
import { memberApi } from "@/lib/membership";

export async function bindDevice(input: {
  installation: string;
  endpoint: string;
  p256dh: string;
  auth: string;
}) {
  const res = await memberApi("push/subscriptions", input, "POST");
  if (!res.ok) throw Error("Cannot bind device");
  const { binding } = await res.json();
  const jar = await cookies();
  jar.set("football-installation", input.installation, {
    httpOnly: true,
    path: "/",
    sameSite: "strict",
    secure: process.env.NEXT_PUBLIC_SITE_URL?.startsWith("https:"),
    maxAge: 31536000,
  });
  jar.set("football-binding", binding, {
    path: "/",
    sameSite: "strict",
    httpOnly: true,
    secure: process.env.NEXT_PUBLIC_SITE_URL?.startsWith("https:"),
    maxAge: 31536000,
  });
  return binding as string;
}
export async function revokeDevice() {
  const jar = await cookies(),
    binding = jar.get("football-binding")?.value;
  const install = jar.get("football-installation")?.value;
  if (binding && /^[a-f0-9-]{36}$/i.test(binding)) {
    const proof =
      install && /^[a-f0-9-]{36}$/i.test(install) ? { installation: install } : undefined;
    const res = await memberApi("push/subscriptions/" + binding, proof, "DELETE");
    if (!res.ok) return false;
  }
  jar.delete("football-binding");
  jar.delete("football-installation");
  return true;
}
export async function deviceActive(binding: string) {
  if (
    (await cookies()).get("football-binding")?.value !== binding ||
    !/^[a-f0-9-]{36}$/i.test(binding)
  )
    return false;
  const res = await memberApi("push/subscriptions/" + binding);
  return res.ok && Boolean((await res.json()).active);
}
