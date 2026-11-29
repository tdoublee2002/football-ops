"use client";

import { useActionState, useState } from "react";
import { submitCredentials } from "./username-actions";
import styles from "./login-screen.module.css";

export default function UsernameForm() {
  const [mode, setMode] = useState<"login" | "signup">("login");
  return (
    <CredentialFields
      key={mode}
      signup={mode === "signup"}
      switchMode={() => setMode(mode === "signup" ? "login" : "signup")}
    />
  );
}

function CredentialFields({ signup, switchMode }: { signup: boolean; switchMode: () => void }) {
  const [username, setUsername] = useState("");
  const [contact, setContact] = useState("");
  const [message, action, pending] = useActionState(
    submitCredentials.bind(null, signup ? "signup" : "login"),
    "",
  );
  return (
    <form action={action} className={styles.credentials}>
      <label>
        ชื่อผู้ใช้
        <input
          name="username"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          autoComplete="username"
          autoCapitalize="none"
          minLength={3}
          maxLength={32}
          required
        />
      </label>
      {signup && (
        <label>
          อีเมลติดต่อ
          <input
            name="contact"
            value={contact}
            onChange={(event) => setContact(event.target.value)}
            type="email"
            autoComplete="email"
            maxLength={254}
            required
          />
        </label>
      )}
      <label>
        รหัสผ่าน
        <input
          name="password"
          type="password"
          autoComplete={signup ? "new-password" : "current-password"}
          minLength={signup ? 8 : undefined}
          required
        />
      </label>
      {signup && <p>ใช้รหัสผ่านอย่างน้อย 8 ตัว ผู้จัดจะตรวจชื่อก่อนอนุมัติให้ลงเตะ</p>}
      {message && (
        <p role="alert">
          {message}
          {!signup && " หากลืมรหัสผ่าน ติดต่อผู้จัดทาง Messenger"}
        </p>
      )}
      <button disabled={pending}>
        {pending ? "กำลังดำเนินการ…" : signup ? "ส่งคำขอสมัครสมาชิก" : "เข้าสู่ระบบด้วยชื่อผู้ใช้"}
      </button>
      <button type="button" disabled={pending} className={styles.switchMode} onClick={switchMode}>
        {signup ? "มีบัญชีแล้ว เข้าสู่ระบบ" : "สมัครสมาชิกใหม่"}
      </button>
    </form>
  );
}
