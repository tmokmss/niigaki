"""渡した楽譜の音が、生成した曲の書き起こしで鳴っているかを測る: compare.py SCORE.abc TRANSCRIPTION_DIR

TRANSCRIPTION_DIR は生成した曲を transcribe.sh にかけた出力。歌は melody_vocal.lab、楽器は melody_full.lab と照合する。
楽譜の音をずらしたときの一致率（偶然の水準）も出す。
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from abc44 import parse

text, check = Path(sys.argv[1]).read_text(), Path(sys.argv[2])
bpm = int(re.search(r"^Q:1/4=(\d+)", text, re.M)[1])
key = re.search(r"^K:(\S+)", text, re.M)[1]
sixteenth = 60 / bpm / 4

notes = {"Vocal": [], "Ins": []}
section, voice, pos = None, None, {"Vocal": 0, "Ins": 0}
for line in text.splitlines():
    if line.startswith("% "):
        section = line[2:]
    elif line.startswith("V: "):
        voice = line.split()[1]
    elif voice and line and not re.match(r"[A-Z]:", line):
        for bar in filter(None, line.split("|")):
            if bar.startswith("Z"):
                pos[voice] += 16 * int(bar[1:] or 1)
                continue
            x, tied = pos[voice], False
            for p, n, tie in parse(bar, key):
                if p is not None and not tied:
                    notes[voice].append((x * sixteenth, p, section))
                tied, x = tie, x + n
            pos[voice] += 16


def lab(name):
    return [(float(f[0]), float(f[1]), int(f[2])) for f in (l.split() for l in (check / name).read_text().splitlines()) if len(f) >= 3]


def hits(ref, heard, offset):
    return [any(h[2] % 12 == p % 12 for h in heard if h[0] - 0.12 <= t + offset < h[1]) for t, p, _ in ref]


for voice, file in (("Vocal", "melody_vocal.lab"), ("Ins", "melody_full.lab")):
    ref, heard = notes[voice], lab(file)
    if not ref:
        continue
    offset = max((o / 100 for o in range(-50, 51, 2)), key=lambda o: sum(hits(ref, heard, o)))
    got = hits(ref, heard, offset)
    chance = max(
        sum(hits([(t, p + s, x) for t, p, x in ref], heard, o / 100)) for s in (1, 2, 5, 7) for o in range(-50, 51, 10)
    )
    print(f"{voice}: {sum(got)}/{len(ref)} = {sum(got) / len(ref):.0%} same pitch class "
          f"(chance, shifted 1-7 semitones: at most {chance / len(ref):.0%}); offset {offset:+.2f}s")
    by = {}
    for (_, _, s), g in zip(ref, got):
        by.setdefault(s, [0, 0])
        by[s][0] += g
        by[s][1] += 1
    print("  " + ", ".join(f"{s} {a}/{b}" for s, (a, b) in by.items()))
