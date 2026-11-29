import Link from "next/link";
import { appName } from "../brand";
import styles from "./information.module.css";

export default function InformationLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className={styles.page}>
      <header>
        <Link href="/" aria-label={`กลับหน้าหลัก ${appName}`}>
          {appName}.
        </Link>
      </header>
      <article>{children}</article>
    </main>
  );
}
