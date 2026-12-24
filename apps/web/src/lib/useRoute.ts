import { useEffect, useEffectEvent, useState } from "react";

export type View = "landing" | "workspace";

export interface Route {
  view: View;
  /** Which saved example the landing page shows, counted from 0. */
  example: number;
}

/** The view and the chosen example live in the query string, so Back, reload and shared
 *  links work: "/?view=workspace", "/?example=2". */
export function readRoute(search: string): Route {
  const params = new URLSearchParams(search);
  const example = Number(params.get("example") ?? 1);
  return {
    view: params.get("view") === "workspace" ? "workspace" : "landing",
    example: Number.isInteger(example) && example > 0 ? example - 1 : 0,
  };
}

export function hrefFor({ view, example }: Route): string {
  if (view === "workspace") return "/?view=workspace";
  return example > 0 ? `/?example=${example + 1}` : "/";
}

/** Marks a workspace entry opened from the landing page, so Home can go back to it. */
interface EntryState {
  fromLanding?: boolean;
}

/** `onMove` applies a move the browser made (Back, Forward); it gets the new route and the setter. */
export function useRoute(onMove: (next: Route, apply: () => void) => void) {
  const [route, setRoute] = useState(() => readRoute(window.location.search));
  const moved = useEffectEvent(() => {
    const next = readRoute(window.location.search);
    // Also fires for in-page anchors, which change nothing here.
    if (next.view !== route.view) onMove(next, () => setRoute(next));
    else if (next.example !== route.example) setRoute(next);
  });
  useEffect(() => {
    const listener = () => moved();
    window.addEventListener("popstate", listener);
    return () => window.removeEventListener("popstate", listener);
  }, []);

  return {
    route,
    openWorkspace() {
      const next: Route = { ...route, view: "workspace" };
      window.history.pushState({ fromLanding: true } satisfies EntryState, "", hrefFor(next));
      setRoute(next);
    },
    /** Goes back when the landing page is the previous entry; otherwise adds one. */
    openLanding(apply: (change: () => void) => void) {
      if ((window.history.state as EntryState | null)?.fromLanding) {
        window.history.back(); // popstate does the rest
        return;
      }
      const next: Route = { ...route, view: "landing" };
      window.history.pushState(null, "", hrefFor(next));
      apply(() => setRoute(next));
    },
    showExample(example: number) {
      const next: Route = { view: "landing", example };
      window.history.replaceState(window.history.state, "", hrefFor(next));
      setRoute(next);
    },
  };
}
