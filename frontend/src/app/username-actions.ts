"use server";

import { createHash } from "node:crypto";
import { redirect } from "next/navigation";
import { authClient } from "@/lib/supabase";

export async function submitCredentials(mode: "login" | "signup", _: string, form: FormData) {
  const username = String(form.get("username") ?? "").trim();
  const password = String(form.get("password") ?? "");
  if (!/^[a-zA-Z0-9ก-ฮเ-ไ][a-zA-Z0-9ก-ฺเ-๙._-]{2,31}$/.test(username))
    return "ใช้ชื่อผู้ใช้ 3–32 ตัว เช่น ชื่อเล่นในกลุ่ม โดยไม่เว้นวรรค";
  if (!password || Buffer.byteLength(password) > 72) return "กรุณาตรวจสอบความยาวของรหัสผ่าน";
  try {
    if (mode === "signup") {
      if (password.length < 8) return "ใช้รหัสผ่านอย่างน้อย 8 ตัว";
      const response = await fetch(
        new URL("/api/v1/auth/signup", process.env.NEXT_PUBLIC_API_URL),
        {
          method: "POST",
          cache: "no-store",
          redirect: "error",
          signal: AbortSignal.timeout(12000),
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username, password, contact_email: form.get("contact") }),
        },
      );
      if (response.status === 409) return "ชื่อนี้ถูกใช้แล้ว ลองชื่ออื่นหรือเข้าสู่ระบบ";
      if (response.status === 422) return "กรุณาตรวจชื่อผู้ใช้ อีเมล และรหัสผ่านอีกครั้ง";
      if (response.status === 429) return "มีคำขอจำนวนมาก กรุณารอสักครู่แล้วลองใหม่";
      if (!response.ok) return "สมัครสมาชิกไม่ได้ในขณะนี้ กรุณาลองอีกครั้ง";
    }
    const digest = createHash("sha256").update(username.toLowerCase()).digest("hex");
    const { error } = await (
      await authClient(true)
    ).auth.signInWithPassword({
      email: digest + "@players.football-ops.invalid",
      password,
    });
    if (error) {
      if (mode === "signup") return "สร้างบัญชีแล้ว กรุณาเข้าสู่ระบบด้วยชื่อผู้ใช้และรหัสผ่าน";
      return error.status === 429 ? "กรุณารอสักครู่ก่อนลองอีกครั้ง" : "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง";
    }
  } catch {
    return "เชื่อมต่อไม่ได้ กรุณาลองเข้าสู่ระบบอีกครั้ง";
  }
  redirect("/");
}
