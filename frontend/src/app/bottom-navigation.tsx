import {
  CalendarDays,
  ClipboardList,
  House,
  LayoutGrid,
  UserRound,
  UsersRound,
} from "lucide-react";
import Link from "./navigation-link";

const destinations = [
  { view: "center", label: "ภาพรวม", Icon: LayoutGrid },
  { view: "booking", label: "จองสนาม", Icon: CalendarDays },
  { view: "home", label: "หน้าหลัก", Icon: House },
  { view: "tasks", label: "งาน", Icon: ClipboardList },
  { view: "members", label: "สมาชิก", Icon: UsersRound },
  { view: "profile", label: "โปรไฟล์", Icon: UserRound },
];

export default function BottomNavigation({
  current,
  sessionId,
}: {
  current: string;
  sessionId?: string;
}) {
  return (
    <nav className="dock" aria-label="เมนูหลัก">
      {destinations.map(({ view, label, Icon }) => {
        const params = new URLSearchParams({ view });
        if (sessionId && ["center", "booking", "tasks"].includes(view))
          params.set("sid", sessionId);
        return (
          <Link
            key={view}
            href={view === "home" ? "/" : "/?" + params.toString()}
            prefetch={false}
            aria-current={view === current ? "page" : undefined}
          >
            <Icon aria-hidden="true" size={20} />
            <span>{label}</span>
          </Link>
        );
      })}
    </nav>
  );
}
