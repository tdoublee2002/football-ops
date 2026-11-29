"use client";

import type { ButtonHTMLAttributes } from "react";
import { useFormStatus } from "react-dom";

export default function BookingSubmit({
  children,
  disabled,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement>) {
  const { pending, data } = useFormStatus();
  const submitting = pending && (!props.name || data?.get(props.name) === props.value);
  return (
    <button {...props} type="submit" disabled={disabled || pending} aria-busy={submitting}>
      {submitting ? "กำลังบันทึก…" : children}
    </button>
  );
}
