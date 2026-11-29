"""Fan out in the business transaction. A permanent receipt survives inbox retention."""

from datetime import datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import text

from app.membership import DB, Actor

router = APIRouter(prefix="/api/v1/notifications")

# audience, title, supporting text
POLICY = {
    "registration_open": ("members", "เปิดลงชื่อเตะบอล", "เวลาที่เสนอ · ยังไม่ยืนยันการจอง"),
    "booking_confirmed": ("members", "จองสนามเรียบร้อยแล้ว", "สนามยืนยันการจองแล้ว"),
    "booking_changed": ("members", "เปลี่ยนการจองสนาม", "รายชื่อเดิมยังอยู่ หากไม่สะดวกสามารถถอนชื่อได้"),
    "session_cancelled": ("members", "ยืนยันยกเลิกนัดแล้ว", "สนามยืนยันการยกเลิกแล้ว"),
    "promoted": ("owner", "ได้สิทธิ์ลงสนามแล้ว", "เลื่อนจากคิวสำรองเป็นตัวจริง"),
    "membership_request": ("admin", "คำขอสมาชิกใหม่", "ตรวจสอบคำขอเข้ากลุ่ม"),
    "awaiting_assignment": ("admin", "มีงานรอมอบหมาย", "เลือกผู้รับผิดชอบติดต่อสนาม"),
    "assigned": ("assignee", "คุณได้รับมอบหมายงาน", "ตรวจสอบรายละเอียดก่อนติดต่อสนาม"),
    "contact_review": ("admin_assignee", "งานติดต่อสนามต้องตรวจสอบ", "ตรวจสอบงานที่กำลังดำเนินการ"),
    "alternative": ("admin", "สนามเสนอทางเลือก", "ตรวจสอบข้อเสนอก่อนตัดสินใจ"),
    "reported_confirmed": ("admin", "ตรวจสอบผลการติดต่อสนาม", "ผู้รับผิดชอบรายงานผลจากสนาม"),
    "wednesday_review": ("admin", "ทบทวนการจองสนาม", "ตรวจสอบจำนวนผู้เล่นและเวลาจอง"),
    "urgent_cancel": (
        "admin_assignee",
        "ด่วน · ต้องดำเนินการยกเลิก",
        "ตรวจสอบงานใน Action Center ก่อนติดต่อสนาม",
    ),
    "reminder": ("admin", "เตือนงานยกเลิกสนาม", "การยกเลิกยังไม่เสร็จสิ้น"),
    "urgent": ("admin_assignee", "ด่วน · ยังไม่ได้ยืนยันการยกเลิก", "ตรวจสอบผู้รับผิดชอบก่อนถึงกำหนด"),
    "final": ("admin_assignee", "เตือนครั้งสุดท้ายก่อนหมดเวลา", "ตรวจสอบงานยกเลิกที่ค้างอยู่"),
    "missed_cutoff": ("admin_assignee", "เลยกำหนดยกเลิกสนาม", "ให้ผู้จัดตรวจสอบและแก้ไขด้วยตนเอง"),
}
STAGES = {"urgent_cancel": 120, "reminder": 105, "urgent": 60, "final": 15, "missed_cutoff": 0}


def slot_label(slot):
    if not slot:
        return ""
    start = datetime.fromisoformat(str(slot.get("start_at") or slot["start"])).astimezone(
        ZoneInfo("Asia/Bangkok")
    )
    end = start + timedelta(minutes=slot["minutes"])
    return f"{start:%d/%m/%Y %H:%M}–{end:%H:%M} · {slot['field']}"


async def publish(conn, key, kind, now, *, sid=None, tid=None, subject=None, details=None):
    details = details or {}
    if kind == "booking_changed":
        kind = (
            "session_cancelled"
            if not details["new"]
            else "booking_changed"
            if details["previous"]
            else "booking_confirmed"
        )
    if kind not in POLICY:
        return
    source = f"{sid or 'club'}:{key}"
    if not await conn.scalar(
        text("""INSERT INTO football_ops.notification_receipts VALUES(:source,:now)
        ON CONFLICT DO NOTHING RETURNING true"""),
        {"source": source, "now": now},
    ):
        return
    expires = now + timedelta(hours=24)
    if kind in STAGES:
        cutoff = datetime.fromisoformat(str(details["cutoff"]))
        # Recovery materializes only the currently actionable stage.
        later = [cutoff - timedelta(minutes=m) for m in STAGES.values() if m < STAGES[kind]]
        if later:
            expires = min(later)
            if now >= expires:
                return
    audience, title, message = POLICY[kind]
    if kind == "registration_open":
        message += " · " + slot_label(details)
    if kind in ("booking_confirmed", "booking_changed", "session_cancelled"):
        message += " · " + " → ".join(
            slot_label(v) for v in (details["previous"], details["new"]) if v
        )
    if kind == "promoted":
        message += " · " + details["name"]
    p = dict(
        source=source,
        kind=kind,
        audience=audience,
        title=title,
        message=message,
        sid=sid,
        tid=tid,
        subject=subject,
        decision=details.get("decision_key"),
        urgent=kind in STAGES,
        now=now,
        expires=expires,
        push=audience not in ("members", "owner"),
    )
    await conn.execute(
        text("""
      WITH inserted AS (
        INSERT INTO football_ops.notifications(source,recipient,kind,audience,title,message,
          session_id,task_id,subject_id,decision_key,urgent,created_at,expires_at)
        SELECT :source,u.id,:kind,:audience,:title,:message,:sid,:tid,:subject,
            :decision,:urgent,:now,:expires
        FROM football_ops.users u WHERE membership_status='APPROVED' AND (
          :audience='members' OR (:audience='owner' AND u.id=CAST(:subject AS uuid)) OR
          (:audience IN ('admin','admin_assignee') AND role='ADMIN') OR
          (:audience IN ('assignee','admin_assignee') AND (role='ADMIN' OR is_avatar) AND
           u.id=(SELECT assignee FROM football_ops.booking_tasks WHERE id=CAST(:tid AS uuid))))
        RETURNING id,recipient)
      INSERT INTO football_ops.push_deliveries(notification_id,subscription_id,due_at)
      SELECT i.id,s.id,:now FROM inserted i JOIN football_ops.push_subscriptions s
      ON s.owner_id=i.recipient AND s.active WHERE :push
    """),
        p,
    )


ACCESS = """u.membership_status='APPROVED' AND (
    n.audience IN ('members','owner') OR
    (n.audience IN ('admin','admin_assignee') AND u.role='ADMIN') OR
    (n.audience IN ('assignee','admin_assignee') AND (u.is_avatar OR u.role='ADMIN')
      AND t.assignee=u.id AND (NOT n.urgent OR NOT EXISTS (
        SELECT FROM football_ops.booking_tasks active WHERE active.session_id=n.session_id
        AND active.status IN ('ASSIGNED','PENDING_ASSIGNMENT','IN_PROGRESS')
        AND active.assignee IS DISTINCT FROM u.id))))"""
JOINS = """FROM football_ops.notifications n JOIN football_ops.users u ON u.id=n.recipient
    LEFT JOIN football_ops.booking_tasks t ON t.id=n.task_id"""
VISIBLE = "n.recipient=:uid AND n.created_at > :since AND " + ACCESS


def params(actor, request):
    from app.automation import timestamp

    if actor.membership_status != "APPROVED":
        raise HTTPException(403)
    now = timestamp(request.app.state)
    return dict(uid=actor.id, since=now - timedelta(days=90), now=now)


def destination_for(r):
    admin = r["role"] == "ADMIN"
    if r["kind"] == "membership_request":
        return "/?view=members"
    elif r["kind"] in (
        "awaiting_assignment",
        "assigned",
        "contact_review",
        "alternative",
        "reported_confirmed",
    ):
        return f"/?view=tasks&sid={r['session_id']}"
    elif r["urgent"] or r["kind"] == "wednesday_review":
        return f"/?view={'center' if admin else 'tasks'}&sid={r['session_id']}"
    else:
        return f"/?sid={r['session_id']}"


@router.get("")
async def inbox(
    actor: Actor,
    db: DB,
    request: Request,
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
    before: int | None = None,
):
    p = params(actor, request)
    cursor = (
        """AND (n.created_at,n.id)<(SELECT created_at,id FROM football_ops.notifications
                WHERE id=:before AND recipient=:uid)"""
        if before
        else ""
    )
    async with db.connect() as conn:
        result = await conn.execute(
            text(f"""SELECT n.id,n.kind,n.title,n.message,n.session_id,
        n.task_id,n.urgent,n.created_at,n.read_at,u.role {JOINS} WHERE {VISIBLE} {cursor}
        ORDER BY n.created_at DESC,n.id DESC LIMIT :limit"""),
            dict(p, limit=limit + 1, before=before),
        )
        rows = [dict(r) for r in result.mappings()]
        for r in rows:
            r["href"] = destination_for(r)
            r.pop("role")
        return {"items": rows[:limit], "next": rows[limit - 1]["id"] if len(rows) > limit else None}


@router.get("/unread-count")
async def count(actor: Actor, db: DB, request: Request):
    p = params(actor, request)
    async with db.connect() as conn:
        return {
            "count": await conn.scalar(
                text(f"SELECT count(*) {JOINS} WHERE {VISIBLE} AND read_at IS NULL"), p
            )
        }


async def mark(actor, db, request, nid=None):
    p = params(actor, request)
    extra = "AND n.id=:nid" if nid is not None else "AND n.read_at IS NULL"
    async with db.begin() as conn:
        result = await conn.execute(
            text(f"""UPDATE football_ops.notifications SET read_at=coalesce(read_at,:now)
          WHERE id IN (SELECT n.id {JOINS} WHERE {VISIBLE} {extra}) RETURNING id"""),
            dict(p, nid=nid),
        )
        if nid is not None and not result.first():
            raise HTTPException(404)
    return {"ok": True}


@router.patch("/{nid}/read")
async def mark_one(nid: int, actor: Actor, db: DB, request: Request):
    return await mark(actor, db, request, nid)


@router.post("/read-all")
async def mark_all(actor: Actor, db: DB, request: Request):
    return await mark(actor, db, request)


async def cleanup(conn, now):
    await conn.execute(
        text("DELETE FROM football_ops.notifications WHERE created_at<=:boundary"),
        {"boundary": now - timedelta(days=90)},
    )
