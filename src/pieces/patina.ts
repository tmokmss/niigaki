import type { LofiPiece } from "./types";

// One chord per three beats. The bass descends independently of the Rhodes voicing.
const changes = [
  "E2 G3 B3 D4 E4 F#4",
  "D#2 F#3 A3 B3 D#4 F#4",
  "D2 F#3 A3 B3 D4 E4",
  "C#2 E3 A3 B3 C#4 F#4",
  "C2 G3 B3 D4 E4 G4",
  "B1 G3 B3 D4 E4 F#4",
  "A1 G3 A3 C4 E4 B4",
  "B1 F#3 A3 C#4 D#4 F#4",
];

// Durations in sixteenths. Leave space for the plucked replies.
const theme = [
  "-4 B4:2 -2 F#5:2 G5:2",
  "A5:4 -1 B5:2 -1 D#5:1 F#5:3",
  "G5:4 A5:2 B5:2 -1 F#5:3",
  "G5:3 E5:2 -1 B4:2 C#5:4",
  "D5:2 E5:2 C5:2 D5:2 E5:4",
  "E5:3 D5:1 B4:3 -1 F#5:2 G5:2",
  "A5:2 G5:2 E5:5 -3",
  "F#5:5 -2 B5:1 A5:1 G5:1 F#5:2",
];
const answer = [
  "B4:6 -2 D5:2 E5:2",
  "F#5:3 D#5:1 B4:4 -4",
  "-2 A4:2 D5:3 F#5:1 E5:4",
  "C#5:6 -2 B4:2 A4:2",
  "G4:2 B4:2 D5:4 E5:3 D5:1",
  "B4:6 -2 G4:2 F#4:2",
  "E4:3 A4:1 C5:4 B4:2 A4:2",
  "F#4:4 D#4:2 -2 F#4:2 G4:2",
];
const coda = ["E5:4 D5:2 B4:4 -2", "A4:4 G4:2 E4:6", "-4 B4:2 A4:2 F#4:4", "E4:9 -3"];

export const patina: LofiPiece = {
  kind: "lofi", groove: "waltz", slug: "patina",
  title: "水面の緑青",
  description: "緑眼のジェラシー（東方地霊殿 / ZUN）・ Lo-Fi Waltz ・ 80.5 BPM",
  bpm: 80.5, hues: [158, 178, 136],
  bars: [...theme, ...theme, ...answer, ...theme, ...coda].map((phrase, i) => {
    const chord = i < 32 ? changes[i % 8] : [changes[4], changes[5], changes[7], changes[0]][i - 32];
    const [low, ...c] = chord.split(" ");
    return {
      c, low,
      m: phrase.split(" ").map(token => {
        const [note, length] = token.replace(/^-/, "-:").split(":");
        return [note, Number(length)] as [string, number];
      }),
      bass: i >= 2, beat: i >= 4 && (i < 16 || i >= 20) && i < 32,
      pad: (i >= 8 && i < 16) || (i >= 24 && i < 34),
      fill: i === 7 || i === 23, crash: i === 8 || i === 24,
      open: i < 8 ? 0.55 + i * 0.055 : i < 16 ? 0.96 : i < 24 ? 0.6 + (i - 16) * 0.045 : i < 32 ? 1 : 0.9 - (i - 32) * 0.17,
    };
  }),
};
