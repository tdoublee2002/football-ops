import Link from "next/link";
import UsernameForm from "./username-form";
import { login } from "./actions";
import { appName } from "./brand";
import styles from "./login-screen.module.css";

export default function LoginScreen({ error }: { error?: string }) {
  return (
    <main className={styles.screen}>
      <header className={styles.hero}>
        <strong className={styles.wordmark}>{appName}.</strong>
        <div className={styles.intro}>
          <h1 className={styles.headline} lang="en">
            <span className={styles.mask}>
              <span>Awaken</span>
            </span>{" "}
            <span className={styles.mask}>
              <span>your ego.</span>
            </span>
          </h1>
          <p className={styles.subtitle}>อย่าฝากชะตาไว้ที่ปลายเท้าของผู้อื่น</p>
        </div>
      </header>
      <section className={styles.surface} aria-labelledby="login-title">
        <div>
          <h2 id="login-title">ปลดล็อกอีโก้ของนาย</h2>
          <p>ยืนยันตัวตนก่อนลงสนาม</p>
        </div>
        <div className={styles.signIn}>
          {error && <p role="alert">{error}</p>}
          <UsernameForm />
          <form action={login} className={styles.facebook}>
            <button type="submit">
              <svg
                aria-hidden="true"
                focusable="false"
                viewBox="0 0 24 24"
                width="21"
                height="21"
                fill="currentColor"
              >
                <path d="M24 12a12 12 0 1 0-13.875 11.855v-8.386H7.078V12h3.047V9.356c0-3.007 1.792-4.669 4.533-4.669 1.313 0 2.686.235 2.686.235v2.953H15.83c-1.49 0-1.955.925-1.955 1.874V12h3.328l-.532 3.469h-2.796v8.386A12.002 12.002 0 0 0 24 12Z" />
              </svg>
              เข้าสู่ระบบด้วย Facebook
            </button>
          </form>
          <small>สำหรับสมาชิกกลุ่มเท่านั้น</small>
          <Link href="/privacy" className={styles.privacy}>
            นโยบายความเป็นส่วนตัว
          </Link>
        </div>
      </section>
    </main>
  );
}
