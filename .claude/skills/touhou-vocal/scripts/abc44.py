"""SheetSage2 の ABC（L:1/16）の小節を、ACE Music に渡す歌ものの楽譜に組み直す部品。

小節は (コード名, 音符の文字列) の組で扱う。3/4 の小節は to_44 で 3+3+2 のリズムの 4/4 の1小節に引き伸ばす。
"""

import re

STEPS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
TOKEN = re.compile(r"([\^=_]*)([A-Ga-gz])([,']*)(\d*)(-?)")
SHARP_KEYS = {"C": [], "Am": [], "G": ["F"], "Em": ["F"], "D": ["F", "C"], "Bm": ["F", "C"]}
FLAT_KEYS = {"F": ["B"], "Dm": ["B"], "Bb": ["B", "E"], "Gm": ["B", "E"]}


def signature(key):
    if key in SHARP_KEYS:
        return {k: 1 for k in SHARP_KEYS[key]}
    return {k: -1 for k in FLAT_KEYS[key]}


def parse(text, key="Em"):
    """[(midi または None, 16分の長さ, タイ)]。調号と小節内の臨時記号を反映する。"""
    sig, out, accidentals = signature(key), [], {}
    for acc, letter, octave, length, tie in TOKEN.findall(re.sub(r'"[^"]*"', "", text)):
        n = int(length or 1)
        if letter == "z":
            out.append((None, n, False))
            continue
        octv = (5 if letter.islower() else 4) + octave.count("'") - octave.count(",")
        k = (letter.upper(), octv)
        if acc:
            accidentals[k] = acc.count("^") - acc.count("_")
        out.append((12 * (octv + 1) + STEPS[letter.upper()] + accidentals.get(k, sig.get(letter.upper(), 0)), n, bool(tie)))
    return out


def stretch(x):
    return x * 1.5 if x <= 4 else 6 + (x - 4) * 1.5 if x <= 8 else 12 + (x - 8)


def to_44(notes):
    """3/4 の1小節（12個の16分）を 4/4 の1小節（16個）にする。拍の頭は 0,6,12 に移る。"""
    out, x = [], 0
    for pitch, n, tie in notes:
        a, b = stretch(x), stretch(x + n)
        assert a == int(a) and b == int(b), f"16分の奇数位置の音は 3+3+2 に割り切れない: {notes}"
        out.append((pitch, int(b - a), tie))
        x += n
    assert x == 12, f"3/4 の小節が12個の16分になっていない: {notes}"
    return out


def render(notes, key="Em"):
    """調号に合わせて書く。小節内で前に付けた臨時記号と高さが変わるときだけ記号を書く。"""
    sig = signature(key)
    text, written = "", {}
    for pitch, n, tie in notes:
        if pitch is None:
            text += f"z{n if n > 1 else ''}"
            continue
        pc = pitch % 12
        letter = next((l for l, st in STEPS.items() if (st + sig.get(l, 0)) % 12 == pc), None)
        if letter is None:
            letter = next((l for l, st in STEPS.items() if st == pc), None) or next(l for l, st in STEPS.items() if (st + 1) % 12 == pc)
        alter = (pc - STEPS[letter] + 6) % 12 - 6
        octv = (pitch - STEPS[letter] - alter) // 12 - 1
        acc = ""
        if alter != written.get((letter, octv), sig.get(letter, 0)):
            acc = {1: "^", -1: "_", 0: "="}[alter]
            written[(letter, octv)] = alter
        body = acc + (letter.lower() + "'" * (octv - 5) if octv >= 5 else letter + "," * (4 - octv))
        text += body + (str(n) if n > 1 else "") + ("-" if tie else "")
    return text


def bars(material, semitones=0, key="Em", meter=3):
    """[(コード, 3/4 か 4/4 の音符)] → [(コード, 4/4 の音符のリスト)]。semitones で移調する。"""
    out = []
    for chord, s in material:
        notes = parse(s, key)
        notes = to_44(notes) if meter == 3 else notes
        out.append((chord, [(p + semitones if p is not None else None, n, t) for p, n, t in notes]))
    return out


def section(name, bars44, sung, key="Em"):
    """モデルが自分で書く楽譜と同じ形: 4小節ごとに Vocal 行（コード名つき）と Ins 行。"""
    lines = [f"% {name}"]
    for i in range(0, len(bars44), 4):
        chunk = bars44[i : i + 4]
        vocal = "|".join(f'"{c}"' + (render(n, key) if sung else "z16") for c, n in chunk)
        ins = f"Z{len(chunk)}|" if sung else "|".join(render(n, key) for _, n in chunk) + "|"
        lines += ["V: Vocal", vocal + "|", "V: Ins", ins]
    return lines


def score(parts, bpm, key="Em"):
    """parts: [(区間名, 4/4 の小節, 歌うか)]。区間名は intro / verse / pre-chorus / chorus / interlude / bridge / outro。"""
    head = [
        "X:1", "T:", "M:4/4", "L:1/16", f"Q:1/4={bpm}",
        'V: Vocal clef=treble name="Vocal Melody" snm="Vocal"',
        'V: Ins clef=treble name="Ins Melody" snm="Inst."',
        f"K:{key}",
    ]
    return "\n".join(head + [line for p in parts for line in section(*p, key=key)]) + "\n"


if __name__ == "__main__":
    import sys

    text = open(sys.argv[1]).read()
    key = re.search(r"^K:(\S+)", text, re.M)[1]
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    voice, pitches = None, {}
    for line in text.splitlines():
        if line.startswith("V: "):
            voice = line.split()[1]
        elif voice and line and not re.match(r"[A-Z]:|%", line):
            for bar in filter(None, line.split("|")):
                if not bar.startswith("Z"):
                    pitches.setdefault(voice, []).extend(p for p, _, _ in parse(bar, key) if p is not None)
    for v, ps in pitches.items():
        ps.sort()
        q = lambda f: ps[min(int(f * len(ps)), len(ps) - 1)]
        print(v, len(ps), "notes:", " ".join(f"{k} {names[q(f) % 12]}{q(f) // 12 - 1}" for k, f in
                                          (("min", 0), ("p10", .1), ("median", .5), ("p90", .9), ("max", 1))))
