"use client";

import { useActionState } from "react";
import { openRegistration } from "./booking-actions";
import BookingSubmit from "./booking-submit";

export default function OpenRegistration() {
  const [error, submit] = useActionState(openRegistration, "");
  return (
    <details className="open-registration op-card">
      <summary>เปิดนัดให้ลงชื่อ</summary>
      <form action={submit}>
        <label>
          สนาม · Polo Football Park
          <select name="field" required>
            {["POLO 1", "POLO 2", "POLO 3", "POLO 4"].map((field) => (
              <option key={field}>{field}</option>
            ))}
          </select>
        </label>
        <label>
          วันเตะ
          <input type="date" name="date" required />
        </label>
        <small>เสาร์หรืออาทิตย์ · 12:00–18:00 น. ตามเวลาไทย</small>
        <div className="opening-times">
          <label>
            เวลาเริ่ม
            <input type="time" name="start" defaultValue="13:00" min="12:00" max="18:00" required />
          </label>
          <label>
            เวลาจบ
            <input type="time" name="end" defaultValue="14:30" min="12:00" max="18:00" required />
          </label>
        </div>
        <label>
          สถานะการจอง
          <select name="booking_status" defaultValue="proposed">
            <option value="proposed">เสนอเวลา · รอสนามยืนยัน</option>
            <option value="confirmed">ได้รับการยืนยันจากสนามแล้ว</option>
          </select>
        </label>
        {error && <p role="alert">{error}</p>}
        <BookingSubmit>ยืนยันเปิดรับลงชื่อ</BookingSubmit>
      </form>
    </details>
  );
}
