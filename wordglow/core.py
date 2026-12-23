"""Turn timed words into styled, word-by-word captions. No dependencies."""
import json
import re
import unicodedata
from dataclasses import asdict, dataclass

STYLES = ("glow", "reveal", "box", "clean")
POSITIONS = {"bottom": 2, "middle": 5, "top": 8}

_SENTENCE_END = (".", "!", "?", ";", "…", "\u037e")
_SRT_TIME = re.compile(
    r"(\d+):(\d\d):(\d\d)[,.](\d{1,3})\s*-->\s*(\d+):(\d\d):(\d\d)[,.](\d{1,3})"
)
_ACUTE, _DIAERESIS = "\u0301", "\u0308"


@dataclass
class Word:
    text: str
    start: float
    end: float


# ---------- reading and saving words ----------

def words_from_srt(content):
    """Read an SRT. Each cue's time is shared between its words by length."""
    words = []
    for block in re.split(r"\n\s*\n", content.replace("\r\n", "\n").strip("\ufeff\n ")):
        lines = block.split("\n")
        for i, line in enumerate(lines):
            match = _SRT_TIME.search(line)
            if match:
                break
        else:
            continue
        g = match.groups()
        start = int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]) + int(g[3].ljust(3, "0")) / 1000
        end = int(g[4]) * 3600 + int(g[5]) * 60 + int(g[6]) + int(g[7].ljust(3, "0")) / 1000
        tokens = re.sub(r"<[^>]+>", "", " ".join(lines[i + 1:])).split()
        total = sum(len(t) + 1 for t in tokens)
        t = start
        for token in tokens:
            step = (end - start) * (len(token) + 1) / total
            words.append(Word(token, t, t + step))
            t += step
    return words


def words_from_json(content):
    return [Word(str(w["text"]), float(w["start"]), float(w["end"])) for w in json.loads(content)]


def words_to_json(words):
    rows = (json.dumps(asdict(w), ensure_ascii=False) for w in words)
    return "[\n  " + ",\n  ".join(rows) + "\n]\n"


# ---------- text ----------

def smart_upper(text):
    """Uppercase that follows Greek rules: capitals lose their accent.

    "καλημέρα" -> "ΚΑΛΗΜΕΡΑ", "ρολόι" -> "ΡΟΛΟΪ", and the word "ή" (or) stays "Ή".
    Accents in other languages are kept.
    """
    if unicodedata.normalize("NFC", text.strip(".,!?;:\"'«»()")) in ("ή", "Ή"):
        return text.upper()
    chars = []  # [base letter, combining marks]
    for ch in unicodedata.normalize("NFD", text):
        if unicodedata.combining(ch) and chars:
            chars[-1][1] += ch
        else:
            chars.append([ch, ""])
    out = []
    split_vowels = False
    for base, marks in chars:
        greek = "\u0370" <= base <= "\u03ff"
        if greek:
            # An accent on the first vowel means the pair is said separately.
            if split_vowels and base.lower() in "ιυ" and not marks:
                marks = _DIAERESIS
            split_vowels = _ACUTE in marks and base.lower() in "αεο"
            marks = marks.replace(_ACUTE, "")
        else:
            split_vowels = False
        out.append(base.upper() + marks)
    return unicodedata.normalize("NFC", "".join(out))


# ---------- grouping ----------

def group_words(words, max_words=3, max_chars=20, max_gap=0.6):
    """Split words into short captions, breaking on pauses and sentence ends."""
    groups, current = [], []
    for word in words:
        if current:
            length = sum(len(w.text) + 1 for w in current) + len(word.text)
            if (
                len(current) >= max_words
                or length > max_chars
                or word.start - current[-1].end > max_gap
                or current[-1].text.endswith(_SENTENCE_END)
            ):
                groups.append(current)
                current = []
        current.append(word)
    if current:
        groups.append(current)
    return groups


# ---------- ASS output ----------

def ass_color(hex_color):
    match = re.fullmatch(r"#?([0-9a-fA-F]{2})([0-9a-fA-F]{2})([0-9a-fA-F]{2})", hex_color)
    if not match:
        raise ValueError(f"'{hex_color}' is not a color like #FFD400")
    r, g, b = match.groups()
    return f"&H{b}{g}{r}&".upper()


def _time(centiseconds):
    s, cs = divmod(centiseconds, 100)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape(text):
    # Braces start style commands and backslashes start escapes in ASS.
    return text.replace("\\", "⧵").replace("{", "(").replace("}", ")")


def build_ass(words, width, height, style="glow", color="#FFD400", font="Arial",
              size=1.0, position="bottom", max_words=3, uppercase=True):
    """Return the text of an .ass subtitle file."""
    if style not in STYLES:
        raise ValueError(f"unknown style '{style}'")
    active = ass_color(color)
    short = min(width, height)
    font_size = round(short * 0.095 * size)
    outline = max(2, round(font_size * 0.09))
    border = 3 if style == "box" else 1
    border_color = "&H00101010" if style == "box" else "&H00000000"
    if style == "box":
        outline = round(font_size * 0.22)
    # Clear of the buttons and caption that apps draw over vertical video.
    margin_v = round(height * (0.24 if height > width else 0.08))
    margin_h = round(width * 0.08)

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{font.replace(",", " ")},{font_size},&H00FFFFFF,&H00FFFFFF,{border_color},{border_color},-1,0,0,0,100,100,0,0,{border},{outline},0,{POSITIONS[position]},{margin_h},{margin_h},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    words = sorted((w for w in words if w.text.strip()), key=lambda w: w.start)
    groups = group_words(words, max_words=max_words)
    lines = []
    for gi, group in enumerate(groups):
        texts = [_escape(smart_upper(w.text) if uppercase else w.text) for w in group]
        starts = [round(w.start * 100) for w in group]
        finish = round(max(group[-1].end, group[-1].start + 0.1) * 100) + 15
        if gi + 1 < len(groups):
            finish = min(finish, round(groups[gi + 1][0].start * 100))
        if style == "clean":
            steps = [(starts[0], finish, None)]
        else:
            steps = list(zip(starts, starts[1:] + [finish], range(len(group))))
        first = True
        for start, end, current in steps:
            if end <= start:
                continue
            parts = []
            for i, text in enumerate(texts):
                if current is None:
                    parts.append(text)
                elif i == current:
                    parts.append(f"{{\\c{active}}}{text}{{\\r}}")
                elif style == "reveal" and i > current:
                    # Invisible but still laid out, so the line never jumps.
                    parts.append(f"{{\\alpha&HFF&}}{text}{{\\r}}")
                else:
                    parts.append(text)
            # A quick pop on the first word only, so lines don't jitter.
            pop = ""
            if first and style != "box":
                pop = "{\\fscx88\\fscy88\\t(0,90,\\fscx100\\fscy100)}"
                # \r would cancel the pop for the words after it.
                parts = [p.replace("{\\r}", "{\\c&HFFFFFF&\\alpha&H00&}") for p in parts]
            first = False
            lines.append(f"Dialogue: 0,{_time(start)},{_time(end)},Main,,0,0,0,,{pop}{' '.join(parts)}")
    return header + "\n".join(lines) + "\n"
