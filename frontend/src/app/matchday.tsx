"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import {
  Bell,
  CircleCheck,
  Circle,
  CirclePlus,
  X,
  ChevronRight,
  Clock3,
  House,
  MapPin,
  UserRound,
} from "lucide-react";
import { appName } from "./brand";

// Deterministic visual-review fixture. No production session or participant data.
const match = {
  date: "เสาร์ 5 ธันวาคม",
  isoDate: "2026-12-05",
  time: "13:00–15:30 น.",
  venue: "Polo Football Park",
  field: "POLO 1",
  capacity: 21,
  players: [
    "ต้า",
    "บอส",
    "ลัค",
    "จูน",
    "มิน",
    "นัท",
    "ปอนด์",
    "ออม",
    "พีท",
    "โอม",
    "ฟ้า",
    "จิน",
    "กาย",
    "ซัน",
    "อิง",
    "คิม",
    "นนท์",
    "ต้น",
  ],
};

export default function Home() {
  // Ordered fixture entries simulate the confirmed roster followed by its FIFO queue.
  const [entries, setEntries] = useState(
    match.players.map((name, i) => ({ id: "fixture-" + i, name, owned: false })),
  );
  const [self, setSelf] = useState(true);
  const [guests, setGuests] = useState<{ id: string; name: string }[]>([]);
  const [removed, setRemoved] = useState<string[]>([]);
  const dialog = useRef<HTMLDialogElement>(null);
  const owned = entries.filter((e) => e.owned);
  const hasSelf = owned.some((e) => e.id === "self");
  const count = Math.min(entries.length, match.capacity);
  const added = guests.filter((g) => g.name.trim()).length + Number(self && !hasSelf);
  const available = Math.max(0, match.capacity - (entries.length - removed.length));
  const waiting = Math.max(0, added - available);
  const total = owned.length - removed.length + added;
  const trigger = owned.length
    ? "จัดการการลงชื่อ"
    : count === match.capacity
      ? "ลงชื่อสำรอง"
      : "ลงชื่อเตะบอล";
  function openSheet() {
    setSelf(!owned.length);
    setGuests([]);
    setRemoved([]);
    dialog.current?.showModal();
  }
  function save() {
    const next = entries.filter((e) => !removed.includes(e.id));
    if (self && !hasSelf) next.push({ id: "self", name: "คุณ", owned: true });
    next.push(...guests.map((g) => ({ ...g, name: g.name.trim(), owned: true })));
    setEntries(next);
    dialog.current?.close();
  }
  return (
    <main className="matchday" id="home">
      <header className="hero">
        <div className="topline">
          <span className="wordmark">{appName}.</span>
          <button className="bell" popoverTarget="preview-note" aria-label="การแจ้งเตือน (ตัวอย่าง)">
            <Bell />
          </button>
        </div>
        <div className="intro">
          <p lang="en">CALLING ALL EGOISTS</p>
          <h1 lang="en">Egoists.</h1>
          <p>ผู้ล่าประตูไม่ฝากความหวังไว้กับใคร</p>
        </div>
      </header>
      <div className="sheet">
        <section aria-labelledby="match-date">
          <div className="row eyebrow">
            <span className="status">จองสนามแล้ว</span>
            <span>{match.field}</span>
          </div>
          <h2 id="match-date">
            <time dateTime={match.isoDate}>{match.date}</time>
          </h2>
          <p className="detail time">
            <Clock3 aria-hidden="true" />
            {match.time}
          </p>
          <p className="detail venue">
            <MapPin aria-hidden="true" />
            {match.venue}
          </p>
        </section>
        <section className="roster" aria-labelledby="roster-title">
          <div className="row">
            <h3 id="roster-title">ใครมาเตะบ้าง</h3>
            <p className="count">
              {count}
              <span>/{match.capacity}</span>
            </p>
          </div>
          <div className="row faces-row">
            <div className="faces" aria-hidden="true">
              {match.players.slice(0, 5).map((name) => (
                <span key={name}>{name[0]}</span>
              ))}
            </div>
            <button className="roster-link" popoverTarget="roster-preview">
              ดูรายชื่อ <ChevronRight size={15} />
            </button>
          </div>
          <progress max={match.capacity} value={count} aria-label="จำนวนผู้เล่นที่ลงชื่อ" />
          <p className="remaining">เหลืออีก {match.capacity - count} ที่</p>
        </section>
        <div className="actions">
          <button className="join" onClick={openSheet}>
            {trigger}
          </button>
        </div>
        <nav className="dock" aria-label="เมนูหลัก">
          <a href="#home" aria-label="หน้าหลัก" aria-current="page">
            <House />
          </a>
          <Link prefetch={false} href="/?view=profile" aria-label="โปรไฟล์">
            <UserRound />
          </Link>
        </nav>
        <small className="fixture-label">ข้อมูลจำลอง</small>
      </div>
      <dialog ref={dialog} className="registration" aria-labelledby="registration-title">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            save();
          }}
        >
          <header>
            <h2 id="registration-title">ใครมาเตะบ้าง?</h2>
            <button type="button" onClick={() => dialog.current?.close()} aria-label="ปิด">
              <X size={18} aria-hidden="true" />
            </button>
          </header>
          <div className="registration-body">
            <p>
              {match.date} · {match.time}
            </p>
            {owned.map((e) => (
              <label className="selection" key={e.id}>
                <input
                  type="checkbox"
                  checked={removed.includes(e.id)}
                  onChange={(ev) =>
                    setRemoved(
                      ev.target.checked ? [...removed, e.id] : removed.filter((id) => id !== e.id),
                    )
                  }
                />
                ถอนชื่อ {e.name} · {entries.indexOf(e) < match.capacity ? "ตัวจริง" : "สำรอง"}
              </label>
            ))}
            {!hasSelf && (
              <button
                className="profile-choice"
                type="button"
                aria-pressed={self}
                onClick={() => setSelf(!self)}
              >
                <span className="profile-avatar">
                  <UserRound size={22} aria-hidden="true" />
                </span>
                <span>
                  <strong>คุณ</strong>
                  <small>ลงชื่อให้ตัวเอง</small>
                </span>
                {self ? (
                  <CircleCheck size={20} aria-hidden="true" />
                ) : (
                  <Circle size={20} aria-hidden="true" />
                )}
              </button>
            )}
            {guests.map((guest, i) => (
              <div className="guest-input" key={guest.id}>
                <label>
                  ชื่อเพื่อนคนที่ {i + 1}
                  <input
                    required
                    pattern=".*\S.*"
                    value={guest.name}
                    onChange={(e) =>
                      setGuests(
                        guests.map((g) => (g.id === guest.id ? { ...g, name: e.target.value } : g)),
                      )
                    }
                  />
                </label>
                <button
                  type="button"
                  aria-label={`ลบเพื่อนคนที่ ${i + 1}`}
                  onClick={() => setGuests(guests.filter((g) => g.id !== guest.id))}
                >
                  ลบ
                </button>
              </div>
            ))}
            <button
              className="add-person"
              type="button"
              onClick={() => setGuests([...guests, { id: crypto.randomUUID(), name: "" }])}
            >
              <CirclePlus size={18} aria-hidden="true" /> เพิ่มเพื่อนที่พามาด้วย
            </button>
            {waiting > 0 && (
              <p role="status" className="capacity-note">
                ที่ว่าง {available} ที่ · ผู้ลงชื่อเพิ่ม {waiting} คนจะเข้าคิวสำรองตามลำดับ
              </p>
            )}
          </div>
          <footer>
            <p aria-live="polite">
              จำนวนผู้ลงชื่อ <strong>{total} คน</strong>
            </p>
            <button
              className="join"
              disabled={(!added && !removed.length) || guests.some((g) => !g.name.trim())}
            >
              {owned.length ? "ยืนยันการเปลี่ยนแปลง" : `ยืนยันการลงชื่อ ${added} คน`}
            </button>
          </footer>
        </form>
      </dialog>
      <section
        popover="auto"
        id="roster-preview"
        aria-labelledby="names-title"
        className="preview-pop"
      >
        <h2 id="names-title">รายชื่อตัวอย่าง · {count} คน</h2>
        <ol>
          {entries.slice(0, count).map((e) => (
            <li key={e.id}>
              {e.name}
              {e.owned && e.id !== "self" ? " · เพื่อนของคุณ" : ""}
            </li>
          ))}
        </ol>
        {entries.length > count && (
          <>
            <h3>คิวสำรอง</h3>
            <ol>
              {entries.slice(count).map((e) => (
                <li key={e.id}>
                  {e.name}
                  {e.owned && e.id !== "self" ? " · เพื่อนของคุณ" : ""}
                </li>
              ))}
            </ol>
          </>
        )}
        <button popoverTarget="roster-preview" popoverTargetAction="hide">
          ปิด
        </button>
      </section>
      <section
        popover="auto"
        id="preview-note"
        aria-labelledby="preview-title"
        className="preview-pop"
      >
        <h2 id="preview-title">ตัวอย่างหน้า Matchday</h2>
        <p>หน้านี้ใช้ข้อมูลจำลอง การลงชื่อมีผลเฉพาะในตัวอย่างนี้</p>
        <button popoverTarget="preview-note" popoverTargetAction="hide">
          กลับหน้านัด
        </button>
      </section>
    </main>
  );
}
