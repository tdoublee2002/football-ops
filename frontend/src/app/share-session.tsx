"use client";
import { X } from "lucide-react";
import { useRef, useState } from "react";
import { readMatch } from "./registration-actions";
import { sessionMessage } from "@/lib/share";
export default function ShareSession({ sid }: { sid: string }) {
  const dialog = useRef<HTMLDialogElement>(null),
    area = useRef<HTMLTextAreaElement>(null);
  const [text, setText] = useState(""),
    [status, setStatus] = useState(""),
    [busy, setBusy] = useState(false);
  async function open() {
    setText("");
    setStatus("");
    setBusy(true);
    dialog.current?.showModal();
    try {
      const match = await readMatch(sid);
      if (!match) throw Error();
      setText(sessionMessage(match, process.env.NEXT_PUBLIC_SITE_URL || location.origin));
    } catch {
      setStatus("โหลดข้อมูลนัดไม่สำเร็จ กรุณาปิดแล้วลองอีกครั้ง");
    } finally {
      setBusy(false);
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setStatus("คัดลอกแล้ว");
    } catch {
      area.current?.focus();
      area.current?.select();
      setStatus(document.execCommand("copy") ? "คัดลอกแล้ว" : "เลือกข้อความไว้แล้ว กดคัดลอกเพื่อแชร์");
    }
  }
  return (
    <>
      <button className="roster-link" onClick={open}>
        แชร์นัดเตะบอล
      </button>
      <dialog ref={dialog} className="registration share-sheet" aria-labelledby="share-heading">
        <header>
          <h2 id="share-heading">แชร์นัดเตะบอล</h2>
          <button aria-label="ปิด" onClick={() => dialog.current?.close()}>
            <X size={20} />
          </button>
        </header>
        {busy && <p>กำลังโหลดรายชื่อ…</p>}
        {text && (
          <>
            <textarea ref={area} aria-label="ข้อความสำหรับแชร์" readOnly value={text} />
            <button className="join" onClick={copy}>
              คัดลอกข้อความ
            </button>
            {typeof navigator.share === "function" && (
              <button
                onClick={async () => {
                  try {
                    await navigator.share({ text });
                  } catch (e) {
                    if (!(e instanceof Error && e.name === "AbortError")) await copy();
                  }
                }}
              >
                แชร์ผ่านแอป
              </button>
            )}
          </>
        )}
        <p role="status">{status}</p>
      </dialog>
    </>
  );
}
