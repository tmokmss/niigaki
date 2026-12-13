"""緑眼のジェラシー（ZUN / 東方地霊殿）の書き起こしの1周目から、歌もの 4/4・180 BPM の楽譜を組む: build.py OUT.abc"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from abc44 import bars, score

# 書き起こしの Ins 声部から写した 3/4 の小節。主題A（1〜16小節）、変奏の後半（25〜32）、副主題B（33〜40）
A = [
    ("Em", "B12"), ("Em", "B4f4g4"), ("B/D#", "a12"), ("B/D#", "b8f4"),
    ("D", "g12"), ("D", "b8f4"), ("F#m7/C#", "g12"), ("F#m7/C#", "b8e'4"),
    ("C", "e'8c'2d'2"), ("C", "e'4f'4g'4"), ("Em/B", "g'8b2f'2"), ("Em/B", "g'4a'4b'4"),
    ("Am", "b'12"), ("Am", "a'4g'4f'4"), ("B", "e'4^d'4e'4"), ("B", "^d'2b2a2g2f2d2"),
]
A2_TAIL = [
    ("C", "e'8B2e2"), ("C", "f4g4b4"), ("Em", "e'8B4"), ("Em", "e4f4g4"),
    ("Am", "a12"), ("Am", "g4f4e4"), ("B", "^d4B2A2G4"), ("B", "F12"),
]
B = [
    ("C", "e12"), ("C", "d4A4G4"), ("D", "F4D4A,4"), ("Em", "B,8e4"),
    ("C", "e12"), ("D", "d4g4f4"), ("Em", "e12-"), ("Em", "e12"),
]

theme = bars(A)
verse = bars(B, 12)
pre = bars(A[8:15], -12) + theme[15:16]
chorus = theme[:8] + bars(A2_TAIL) + bars(B[4:])
outro = theme[:8] + bars(B[4:], 12)
parts = [
    ("intro", theme, False),
    ("verse", verse + verse, True),
    ("pre-chorus", pre, True),
    ("chorus", chorus, True),
    ("interlude", verse, False),
    ("verse", verse, True),
    ("pre-chorus", pre, True),
    ("chorus", chorus, True),
    ("outro", outro, False),
]
Path(sys.argv[1]).write_text(score(parts, 180))
n = sum(len(p[1]) for p in parts)
print(f"{n} bars, {n * 4 * 60 / 180:.1f} s at 180 BPM")
