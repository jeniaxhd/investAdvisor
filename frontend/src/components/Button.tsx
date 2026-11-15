import type { ButtonHTMLAttributes } from "react";

// Central control keeps keyboard, disabled and visual states consistent.
export function Button(props: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button {...props} />;
}
