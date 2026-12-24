import type { LawEntry } from "./lawIndex.ts";

/** Draws the index of the law on a canvas: one line per section, as tall as the number of
 *  provisions under it. Lines spread and rise around the pointer, and a ripple runs out
 *  from a section when it is chosen. It only animates while something is moving. */

const FULL_HEIGHT_AT = 60; // provisions; longer sections are drawn at full height
const DOC_GAP = 7; // empty places between two texts
const LENS = 90; // px either side of the pointer
const SPREAD = 1.5;

export interface FieldState {
  pinned: number;
  /** Entries with a saved example. */
  marked: Set<number>;
}

export interface Field {
  set: (state: FieldState) => void;
  /** Moves the lens; null takes it away. */
  point: (at: { x: number; y: number } | null) => void;
  /** Index of the entry at a point. */
  hit: (x: number, y: number) => number;
  recolor: () => void;
  destroy: () => void;
}

export function createField(canvas: HTMLCanvasElement, entries: LawEntry[], still: boolean): Field | null {
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;

  // Places along the line, with a gap where one text ends and the next begins.
  const places: number[] = [];
  const placeOf: number[] = [];
  entries.forEach((e, i) => {
    if (i > 0 && entries[i - 1]?.docId !== e.docId) for (let g = 0; g < DOC_GAP; g++) places.push(-1);
    placeOf.push(places.length);
    places.push(i);
  });
  const tall = entries.map((e) => Math.max(0.07, Math.sqrt(Math.min(e.size, FULL_HEIGHT_AT) / FULL_HEIGHT_AT)));

  let width = 0;
  let height = 0;
  let rows = 1;
  let perRow = places.length;
  let pitch = 1;
  let colors = { line: "", pin: "" };
  let state: FieldState = { pinned: -1, marked: new Set() };
  let target: { x: number; row: number } | null = null;
  const lens = { x: 0, row: 0, power: 0 };
  let grown = still ? 1 : 0;
  let ripple = 1;
  let frame = 0;
  let last = 0;

  const xOf = (place: number) => ((place % perRow) + 0.5) * pitch;
  const rowOf = (place: number) => Math.floor(place / perRow);

  function draw() {
    if (!ctx || width === 0) return;
    ctx.clearRect(0, 0, width, height);
    const rowHeight = height / rows;
    const pinPlace = placeOf[state.pinned] ?? -1;
    const reach = ripple * Math.max(width * 0.7, 400);
    for (let i = 0; i < entries.length; i++) {
      const place = placeOf[i] ?? 0;
      const row = rowOf(place);
      let x = xOf(place);
      const start = grown * 1.7 - (x / width) * 0.7;
      const t = Math.min(1, Math.max(0, start));
      let h = (tall[i] ?? 0) * 0.74 * (1 - (1 - t) ** 3);
      let near = 0;
      if (lens.power > 0.01 && row === lens.row) {
        const d = (x - lens.x) / LENS;
        if (Math.abs(d) < 1) {
          const m = SPREAD * lens.power;
          x = lens.x + (Math.sign(d) * LENS * (m + 1) * Math.abs(d)) / (m * Math.abs(d) + 1);
          near = (Math.cos(Math.PI * d) + 1) / 2;
          h += near * lens.power * 0.16;
        }
      }
      if (ripple < 1 && pinPlace >= 0) {
        const away = Math.hypot(x - xOf(pinPlace), (row - rowOf(pinPlace)) * rowHeight);
        h += Math.exp(-(((away - reach) / 46) ** 2)) * (1 - ripple) * 0.2;
      }
      const pinned = i === state.pinned;
      if (pinned) h = Math.max(h, 0.6 * t) + 0.06;
      const px = Math.min(h, 1) * (rowHeight - 6);
      ctx.globalAlpha = pinned ? 1 : state.marked.has(i) ? 0.95 : 0.34 + near * lens.power * 0.5;
      ctx.fillStyle = pinned || state.marked.has(i) ? colors.pin : colors.line;
      const w = pinned ? 3 : Math.min(1.25, pitch * 0.62) + near * lens.power * 0.7;
      ctx.beginPath();
      ctx.roundRect(x - w / 2, (row + 1) * rowHeight - px, w, px, w / 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  function step(now: number) {
    const dt = Math.min(48, now - last || 16);
    last = now;
    const ease = 1 - Math.exp(-dt / 70);
    if (target) {
      if (lens.power < 0.02 || lens.row !== target.row) lens.x = target.x;
      lens.row = target.row;
      lens.x += (target.x - lens.x) * ease;
    }
    lens.power += ((target ? 1 : 0) - lens.power) * ease * 0.7;
    grown = Math.min(1, grown + dt / 1300);
    ripple = Math.min(1, ripple + dt / 1000);
    draw();
    const moving =
      grown < 1 ||
      ripple < 1 ||
      Math.abs(lens.power - (target ? 1 : 0)) > 0.01 ||
      (target !== null && Math.abs(target.x - lens.x) > 0.2);
    frame = moving ? requestAnimationFrame(step) : 0;
  }

  function wake() {
    if (still) {
      if (target) Object.assign(lens, target);
      lens.power = target ? 1 : 0;
      ripple = 1;
      draw();
    } else if (!frame) {
      last = performance.now();
      frame = requestAnimationFrame(step);
    }
  }

  function resize() {
    const box = canvas.getBoundingClientRect();
    if (box.width === 0) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = box.width;
    height = box.height;
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
    rows = Math.max(1, Math.round((places.length * 1.9) / width));
    perRow = Math.ceil(places.length / rows);
    pitch = width / perRow;
    draw();
  }

  function recolor() {
    const css = getComputedStyle(canvas);
    colors = {
      line: css.getPropertyValue("--color-ink").trim(),
      pin: css.getPropertyValue("--color-accent").trim(),
    };
    draw();
  }

  const row = (y: number) => Math.min(rows - 1, Math.max(0, Math.floor((y / height) * rows)));
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  recolor();
  resize();
  wake();

  return {
    set(next) {
      if (state.pinned !== next.pinned && state.pinned >= 0) ripple = 0;
      state = next;
      wake();
    },
    point(at) {
      target = at && { x: at.x, row: row(at.y) };
      wake();
    },
    hit(x, y) {
      const place = row(y) * perRow + Math.min(perRow - 1, Math.max(0, Math.floor(x / pitch)));
      // In a gap or past the end: the nearest entry.
      for (let d = 0; d < places.length; d++) {
        for (const p of [place - d, place + d]) {
          const i = places[p];
          if (i !== undefined && i >= 0) return i;
        }
      }
      return 0;
    },
    recolor,
    destroy() {
      cancelAnimationFrame(frame);
      observer.disconnect();
    },
  };
}
