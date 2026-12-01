"""Pure-Python Persian / Dari / Arabic contextual glyph shaper & visual RTL converter.

Converts logical Unicode Persian/Arabic strings into Unicode Presentation Forms-A/B
(isolated, final, initial, medial) + Lam-Alef ligatures, ordered left-to-right for
renderers like Blender FONT curves that lay out glyphs strictly left-to-right.
"""

# (isolated, final, initial, medial) — None if right-joining only (cannot connect to next)
FORMS = {
    "\u0622": ("\uFE81", "\uFE82", None, None),          # آ Alef Madda
    "\u0623": ("\uFE83", "\uFE84", None, None),          # أ Alef Hamza above
    "\u0625": ("\uFE87", "\uFE88", None, None),          # إ Alef Hamza below
    "\u0627": ("\uFE8D", "\uFE8E", None, None),          # ا Alef
    "\u0628": ("\uFE8F", "\uFE90", "\uFE91", "\uFE92"),  # ب Beh
    "\u067E": ("\uFB56", "\uFB57", "\uFB58", "\uFB59"),  # پ Peh
    "\u062A": ("\uFE95", "\uFE96", "\uFE97", "\uFE98"),  # ت Teh
    "\u062B": ("\uFE99", "\uFE9A", "\uFE9B", "\uFE9C"),  # ث Theh
    "\u062C": ("\uFE9D", "\uFE9E", "\uFE9F", "\uFEA0"),  # ج Jeem
    "\u0686": ("\uFB7A", "\uFB7B", "\uFB7C", "\uFB7D"),  # چ Tcheh
    "\u062D": ("\uFEA1", "\uFEA2", "\uFEA3", "\uFEA4"),  # ح Hah
    "\u062E": ("\uFEA5", "\uFEA6", "\uFEA7", "\uFEA8"),  # خ Khah
    "\u062F": ("\uFEA9", "\uFEAA", None, None),          # د Dal
    "\u0630": ("\uFEAB", "\uFEAC", None, None),          # ذ Thal
    "\u0631": ("\uFEAD", "\uFEAE", None, None),          # ر Reh
    "\u0632": ("\uFEAF", "\uFEB0", None, None),          # ز Zain
    "\u0698": ("\uFB8A", "\uFB8B", None, None),          # ژ Jeh
    "\u0633": ("\uFEB1", "\uFEB2", "\uFEB3", "\uFEB4"),  # س Seen
    "\u0634": ("\uFEB5", "\uFEB6", "\uFEB7", "\uFEB8"),  # ش Sheen
    "\u0635": ("\uFEB9", "\uFEBA", "\uFEBB", "\uFEBC"),  # ص Sad
    "\u0636": ("\uFEBD", "\uFEBE", "\uFEBF", "\uFEC0"),  # ض Dad
    "\u0637": ("\uFEC1", "\uFEC2", "\uFEC3", "\uFEC4"),  # ط Tah
    "\u0638": ("\uFEC5", "\uFEC6", "\uFEC7", "\uFEC8"),  # ظ Zah
    "\u0639": ("\uFEC9", "\uFECA", "\uFECB", "\uFECC"),  # ع Ain
    "\u063A": ("\uFECD", "\uFECE", "\uFECF", "\uFED0"),  # غ Ghain
    "\u0641": ("\uFED1", "\uFED2", "\uFED3", "\uFED4"),  # ف Feh
    "\u0642": ("\uFED5", "\uFED6", "\uFED7", "\uFED8"),  # ق Qaf
    "\u06A9": ("\uFB8E", "\uFB8F", "\uFB90", "\uFB91"),  # ک Persian Keheh
    "\u0643": ("\uFED9", "\uFEDA", "\uFEDB", "\uFEDC"),  # ك Arabic Kaf
    "\u06AF": ("\uFB92", "\uFB93", "\uFB94", "\uFB95"),  # گ Gaf
    "\u0644": ("\uFEDD", "\uFEDE", "\uFEDF", "\uFEE0"),  # ل Lam
    "\u0645": ("\uFEE1", "\uFEE2", "\uFEE3", "\uFEE4"),  # م Meem
    "\u0646": ("\uFEE5", "\uFEE6", "\uFEE7", "\uFEE8"),  # ن Noon
    "\u0648": ("\uFEED", "\uFEEE", None, None),          # و Waw
    "\u0647": ("\uFEE9", "\uFEEA", "\uFEEB", "\uFEEC"),  # ه Heh
    "\u06BE": ("\uFBAA", "\uFBAB", "\uFBAC", "\uFBAD"),  # ھ Heh Doachashmee
    "\u06CC": ("\uFBFC", "\uFBFD", "\uFBFE", "\uFBFF"),  # ی Farsi Yeh
    "\u064A": ("\uFEF1", "\uFEF2", "\uFEF3", "\uFEF4"),  # ي Arabic Yeh
    "\u0626": ("\uFE89", "\uFE8A", "\uFE8B", "\uFE8C"),  # ئ Yeh Hamza
    "\u0621": ("\uFE80", None, None, None),              # ء Hamza
}

LAM_ALEF = {
    "\u0622": ("\uFEF5", "\uFEF6"),  # لآ (isolated, final)
    "\u0623": ("\uFEF7", "\uFEF8"),  # لأ
    "\u0625": ("\uFEF9", "\uFEFA"),  # لإ
    "\u0627": ("\uFEFB", "\uFEFC"),  # لا
}


def can_join_next(ch):
    f = FORMS.get(ch)
    return bool(f and f[2] is not None)


def can_join_prev(ch):
    f = FORMS.get(ch)
    return bool(f and f[1] is not None)


def shape_rtl(text: str) -> str:
    """Return visually-ordered (left-to-right) shaped string for a single RTL line."""
    # Remove ZWNJ (\u200c) by treating it as a non-joining break
    chars = list(text)
    tokens = []
    i = 0
    while i < len(chars):
        ch = chars[i]
        if ch == "\u200c":
            tokens.append(("BREAK", ""))
            i += 1
            continue
        if ch == "\u0644" and i + 1 < len(chars) and chars[i + 1] in LAM_ALEF:
            tokens.append(("LAM_ALEF", chars[i + 1]))
            i += 2
            continue
        tokens.append(("CHAR", ch))
        i += 1

    shaped = []
    n = len(tokens)
    for idx, (kind, val) in enumerate(tokens):
        if kind == "BREAK":
            continue
        # Check previous non-break token? No, BREAK intentionally prevents joining!
        prev_joins = False
        if idx > 0 and tokens[idx - 1][0] == "CHAR":
            prev_joins = can_join_next(tokens[idx - 1][1])

        next_joins = False
        if idx + 1 < n:
            nk, nv = tokens[idx + 1]
            if nk == "LAM_ALEF":
                next_joins = True
            elif nk == "CHAR":
                next_joins = can_join_prev(nv)

        if kind == "LAM_ALEF":
            iso, fin = LAM_ALEF[val]
            shaped.append(fin if prev_joins else iso)
        else:
            f = FORMS.get(val)
            if not f:
                shaped.append(val)
            else:
                iso, fin, ini, med = f
                if prev_joins and next_joins and med:
                    shaped.append(med)
                elif prev_joins and fin:
                    shaped.append(fin)
                elif next_joins and ini:
                    shaped.append(ini)
                else:
                    shaped.append(iso)

    # Reverse into visual LTR order (keeping ASCII digit runs intact if any)
    return "".join(reversed(shaped))
