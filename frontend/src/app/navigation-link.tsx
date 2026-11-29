"use client";

import Link, { useLinkStatus } from "next/link";
import type { ComponentProps } from "react";

function PendingStatus() {
  const { pending } = useLinkStatus();
  return pending ? (
    <span className="sr-only" role="status" data-navigation-pending="true">
      กำลังเปิดหน้า…
    </span>
  ) : null;
}

export default function NavigationLink({ children, ...props }: ComponentProps<typeof Link>) {
  return (
    <Link {...props}>
      {children}
      <PendingStatus />
    </Link>
  );
}
