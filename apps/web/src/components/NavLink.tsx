import type { AnchorHTMLAttributes, MouseEvent } from "react";

/** A real link that moves within the app on a plain click; Ctrl/Cmd-click and
 *  middle-click still open a new tab. */
export function NavLink({
  onNavigate,
  ...rest
}: Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "onClick"> & { href: string; onNavigate: () => void }) {
  function onClick(e: MouseEvent) {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    onNavigate();
  }
  return <a {...rest} onClick={onClick} />;
}
