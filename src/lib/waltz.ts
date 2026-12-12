import type { LofiPiece } from "../pieces/types";
import { collector, transpose } from "./score";

export function renderWaltz(piece: LofiPiece) {
  const { events, add } = collector();
  const step = 15 / piece.bpm;
  piece.bars.forEach((bar, i) => {
    const at = (s: number) => (12 * i + s) * step + (s % 2 ? 0.017 : 0);
    const { c, low } = bar;
    const last = i === piece.bars.length - 1;
    add(at(0), "open", [], step * 12, bar.open ?? 1);
    add(at(0), "keys", c, step * (last ? 11 : 7), 0.33);
    if (bar.pad) add(at(0), "pad", c.slice(1, 4), step * 11, 0.55);
    if (!last) {
      const pattern = i % 2 ? [1, 3, 2, 4, 2, 3] : [0, 2, 1, 3, 2, 4];
      pattern.forEach((n, j) => {
        if (!bar.fill || j < 4) add(at(j * 2) + 0.01, "pluck", transpose(c[n], 12), 0.21, j % 3 ? 0.32 : 0.52);
      });
      if (bar.beat) add(at(9), "keys", c.slice(1, 4), step * 1.7, 0.19);
    }
    if (low && bar.bass) {
      add(at(0), "bass", low, step * (last ? 10 : 5), 0.98);
      if (!last) {
        add(at(7), "bass", transpose(low, 12), step * 1.4, 0.55);
        add(at(10), "bass", low, step * 1.6, 0.78);
      }
    }
    if (bar.beat) {
      add(at(0), "kick", "C1", 0.36, 0.91);
      if (!bar.fill) add(at(i % 2 ? 9 : 10), "kick", "C1", 0.24, 0.57);
      add(at(6) + 0.032, "snare", [], 0.18, 0.79);
      if (bar.fill) [8, 9, 10, 11].forEach((s, j) => add(at(s), "snare", [], 0.09, 0.24 + j * 0.13));
      [0, 2, 3, 4, 6, 8, 10, 11].forEach(s => add(at(s), "hat", [], 0.045, s % 4 === 0 ? 0.64 : s % 2 ? 0.17 : 0.4));
    }
    if (bar.crash) add(at(0), "crash", [], 2, 0.65);
    let s = 0;
    for (const [note, n] of bar.m ?? []) {
      if (note !== "-") add(at(s) + 0.026, "lead", note, step * n * 0.91, n > 2 ? 0.68 : 0.53);
      s += n;
    }
  });
  return { events, end: piece.bars.length * 12 * step };
}
