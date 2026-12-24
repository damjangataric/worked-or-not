#!/usr/bin/env python3
"""Pick the look of the result page. Standard library only.

Order (D8): a brand-system pack if given -> a style given on the spot -> the built-in default.
Every source ends up as the same small set of CSS variables, so render.py never cares where they came from.
Colours that would be hard to read are replaced by safe ones, and the reason is recorded in theme["notes"].
"""
import argparse
import base64
import colorsys
import html
import json
import os
import re
import sys
import tempfile
import unicodedata
import urllib.parse
import zipfile

DEFAULT = {
    "name": "Default",
    "vars": {
        "bg": "#FBFBF9",
        "surface": "#F5F6F8",
        "border": "#E2E5EA",
        "text": "#1A1D24",
        "muted": "#5A6170",
        "primary": "#1D3557",
        "accent": "#2563EB",
        "accent-ink": "#2563EB",
        "on-accent": "#FBFBF9",
        "font-body": '"IBM Plex Sans", system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
        "font-heading": '"Piazzolla", Georgia, "Times New Roman", serif',
        "radius": "10px",
    },
    "logo": None,
    "notes": [],
    "brand": False,
    "font_links": [],
}

# The look of the demo pages, for anyone who wants it: the colours, font and layout, never the demo company's name or logo.
# The user's own company name goes on top, with its initials in place of a logo (see initials() below).
ALPINE = {
    "name": "Alpine",
    "vars": {
        "bg": "#FDFEFF",
        "surface": "#F7FAFC",
        "border": "#CFDFEB",
        "text": "#14213D",
        "muted": "#435C7A",
        "primary": "#14213D",
        "accent": "#B84300",
        "font-body": '"Archivo", system-ui, -apple-system, "Segoe UI", "Roboto", "Arial", sans-serif',
        "font-heading": '"Archivo", system-ui, -apple-system, "Segoe UI", "Roboto", "Arial", sans-serif',
        "radius": "14px",
    },
    "colours": ["#B84300", "#CFE3EF", "#14213D", "#2F6096", "#FF6B1A", "#F7FAFC"],
    "bright": "#FF6B1A",
    "fonts": {"Archivo": [("archivo-latin.woff2", "400 800", "100% 110%")]},
}

# Maps brand-system's CSS variables (css/brand.css) to ours.
BRAND_MAP = {
    "bg": ["--color-surface", "--color-background"],
    "surface": ["--color-background", "--color-neutral-100", "--color-neutral-50"],
    "border": ["--color-border", "--color-neutral-200"],
    "text": ["--color-text", "--color-neutral-900"],
    "muted": ["--color-text-muted", "--color-neutral-600"],
    "primary": ["--color-primary"],
    "accent": ["--color-accent"],
    "font-body": ["--font-body"],
    "font-heading": ["--font-heading", "--font-body"],
    "radius": ["--radius-lg", "--radius-md"],
}
# Maps brand-system's tokens.json roles (packs made without css/brand.css) to ours.
TOKEN_MAP = {
    "bg": ["color.role.surface", "color.role.background"],
    "surface": ["color.role.background", "color.neutral.100", "color.neutral.50"],
    "border": ["color.role.border", "color.neutral.200"],
    "text": ["color.role.text", "color.neutral.900"],
    "muted": ["color.role.text-muted", "color.neutral.600"],
    "primary": ["color.role.primary"],
    "accent": ["color.role.accent"],
    "on-accent": ["color.role.on-accent"],
    "font-body": ["font.family.body"],
    "font-heading": ["font.family.heading", "font.family.body"],
    "radius": ["radius.lg", "radius.md"],
}
LOGO_ORDER = ["horizontal-full", "horizontal-mono", "wordmark-full", "symbol-full"]
LOGO_EXT = (".svg", ".png", ".jpg", ".jpeg")


# ---------- colour helpers ----------

def _rgb(hex_):
    h = hex_.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise ValueError(f"not a hex colour: {hex_}")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def luminance(hex_):
    def ch(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in _rgb(hex_))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def is_hex(v):
    try:
        _rgb(v)
        return True
    except (ValueError, AttributeError):
        return False


def same_family(a, b):
    """True when two colours are shades of one hue, such as navy and pale blue."""
    (ha, _, sa), (hb, _, sb) = (colorsys.rgb_to_hls(*_rgb(c)) for c in (a, b))
    return min(sa, sb) > .15 and min(abs(ha - hb), 1 - abs(ha - hb)) < 30 / 360


def mix(a, b, share):
    """`share` of colour a, the rest colour b."""
    return "#" + "".join(f"{round((x * share + y * (1 - share)) * 255):02X}" for x, y in zip(_rgb(a), _rgb(b)))


# ---------- sources ----------

def read_brand_css(path, selector=":root"):
    """The variables of a brand-system css/brand.css file: those in :root, or under another selector."""
    with open(path, encoding="utf-8") as fh:
        css = fh.read()
    m = re.search(re.escape(selector) + r"\s*\{(.*?)\}", css, re.S)
    out = {}
    for name, value in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", m.group(1) if m else ""):
        out[name] = value.strip()
    return out


def is_brand_pack(folder):
    """A brand-system pack: brand.json plus css/brand.css or tokens.json (older packs have only the tokens)."""
    return os.path.isfile(os.path.join(folder, "brand.json")) and (
        os.path.isfile(os.path.join(folder, "css", "brand.css")) or os.path.isfile(os.path.join(folder, "tokens.json")))


def find_brand_packs(search_dirs):
    """Brand-system packs directly inside the given folders (or the folders themselves)."""
    found = []
    for base in search_dirs:
        if not os.path.isdir(base):
            continue
        if is_brand_pack(base):
            found.append(base)
            continue
        for name in sorted(os.listdir(base)):
            full = os.path.join(base, name)
            if os.path.isdir(full) and is_brand_pack(full):
                found.append(full)
    return found


def unpack_brand_zip(path, dest=None):
    """Unzip an uploaded brand pack and return the folder inside it that holds brand.json."""
    dest = dest or tempfile.mkdtemp(prefix="brand-pack-")
    with zipfile.ZipFile(path) as zf:
        for name in zf.namelist():
            target = os.path.realpath(os.path.join(dest, name))
            if not target.startswith(os.path.realpath(dest) + os.sep) and target != os.path.realpath(dest):
                raise ValueError(f"unsafe path in zip: {name}")
        zf.extractall(dest)
    for root, dirs, files in os.walk(dest):
        dirs[:] = sorted(d for d in dirs if d != "__MACOSX")
        if is_brand_pack(root):
            return root
    raise ValueError(f"no brand pack (brand.json with css/brand.css or tokens.json) inside {path}")


def _data_uri(path):
    ext = os.path.splitext(path)[1].lower()
    mime = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(ext)
    if not mime:
        raise ValueError(f"logo must be svg, png or jpg: {path}")
    with open(path, "rb") as fh:
        return f"data:{mime};base64,{base64.b64encode(fh.read()).decode()}"


def read_tokens(path):
    """Flatten a design-tokens file (brand-system tokens.json) to {"color.role.text": "#241E19", ...}, following {refs}."""
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    flat = {}

    def walk(node, prefix):
        if isinstance(node, dict):
            if "$value" in node or ("value" in node and not any(isinstance(v, dict) and ("$value" in v or "value" in v) for v in node.values())):
                flat[prefix] = node.get("$value", node.get("value"))
                return
            for k, v in node.items():
                if not k.startswith("$"):
                    walk(v, f"{prefix}.{k}" if prefix else k)
    walk(raw, "")

    def value(key, depth=0):
        v = flat.get(key)
        if isinstance(v, str) and v.startswith("{") and v.endswith("}") and depth < 10:
            return value(v[1:-1], depth + 1)
        if isinstance(v, dict) and "hex" in v:
            return v["hex"]
        if isinstance(v, dict) and "value" in v and "unit" in v:
            return f'{v["value"]}{v["unit"]}'
        if isinstance(v, list):
            return ", ".join(f'"{f}"' if " " in f and not f.startswith('"') else f for f in (str(x) for x in v))
        return v
    return {k: value(k) for k in flat}


def _pick_logo(folder, meta):
    """The logo for a light page: brand.json's primary light variant, else the usual file names, svg or png."""
    variants = (meta.get("logo") or {}).get("variants") or []
    light = [v for v in variants if v.get("file") and v.get("background", "light") == "light"]
    light.sort(key=lambda v: (not v.get("primary"), v.get("colour") != "full", v.get("layout") != "horizontal"))
    for v in light:
        path = os.path.join(folder, v["file"])
        if os.path.isfile(path) and os.path.splitext(path)[1].lower() in LOGO_EXT:
            return path
    logo_dir = os.path.join(folder, "assets", "logo")
    for name in LOGO_ORDER:
        for ext in LOGO_EXT:
            path = os.path.join(logo_dir, name + ext)
            if os.path.isfile(path):
                return path
    return None


def google_font_links(meta, families):
    """Stylesheet links for brand fonts that brand.json says come from Google Fonts."""
    links = []
    for f in (meta.get("typography") or {}).get("fonts") or []:
        fam = f.get("family")
        if fam and str(f.get("source", "")).lower().replace("_", "-") == "google-fonts" and fam in families and fam not in BUNDLED_FONTS:
            links.append("https://fonts.googleapis.com/css2?family=" + urllib.parse.quote_plus(fam) + ":wght@400;700&display=swap")
    return sorted(set(links))


def from_brand_pack(folder):
    if os.path.isfile(folder) and folder.lower().endswith(".zip"):
        folder = unpack_brand_zip(folder)
    theme = {"name": os.path.basename(os.path.normpath(folder)), "vars": dict(DEFAULT["vars"]), "logo": None,
             "notes": [], "brand": True, "font_links": []}
    set_keys, colours, bright = set(), [], None
    css_path = os.path.join(folder, "css", "brand.css")
    if os.path.isfile(css_path):
        css = read_brand_css(css_path)
        colours = [c for k, c in css.items() if k.startswith("--color-brand-") and is_hex(c)]
        bright = read_brand_css(css_path, '[data-theme="dark"]').get("--color-accent")
        for ours, theirs in BRAND_MAP.items():
            for t in theirs:
                if css.get(t):
                    theme["vars"][ours] = css[t]
                    set_keys.add(ours)
                    break
    tok_path = os.path.join(folder, "tokens.json")
    if os.path.isfile(tok_path):
        try:
            tok = read_tokens(tok_path)
        except (OSError, ValueError) as err:
            tok = {}
            theme["notes"].append(f"could not read tokens.json: {err}")
        colours = colours or [c for k, c in tok.items() if k.startswith("color.brand.") and is_hex(c)]
        for ours, theirs in TOKEN_MAP.items():
            if ours in set_keys:
                continue
            for t in theirs:
                if isinstance(tok.get(t), str) and tok[t]:
                    theme["vars"][ours] = tok[t]
                    set_keys.add(ours)
                    break
    meta = {}
    try:
        with open(os.path.join(folder, "brand.json"), encoding="utf-8") as fh:
            meta = json.load(fh)
        theme["name"] = meta.get("brand", {}).get("name") or theme["name"]
    except (OSError, ValueError):
        pass
    logo = _pick_logo(folder, meta)
    if logo:
        theme["logo"] = _data_uri(logo)
    if "on-accent" not in set_keys:
        theme["vars"].pop("on-accent", None)
    families = {first_family(theme["vars"].get(k)) for k in ("font-body", "font-heading")}
    theme["font_links"] = google_font_links(meta, families)
    return add_balance(make_safe(theme), colours, bright)


def from_style(style, base_dir="."):
    """A style given on the spot: {"primary": "#..", "accent": "#..", "text": .., "bg": .., "font": "..", "heading_font": "..",
    "google_fonts": ["Lexend"], "logo": "path"}. google_fonts lists the fonts to load from Google Fonts."""
    theme = {"name": style.get("name", "Custom"), "vars": dict(DEFAULT["vars"]), "logo": None, "notes": [],
             "brand": bool(style.get("brand", True)), "font_links": []}
    for key in ("primary", "accent", "text", "muted", "bg", "surface", "border"):
        if style.get(key):
            theme["vars"][key] = style[key]
    if style.get("font"):
        theme["vars"]["font-body"] = f'{style["font"]}, {DEFAULT["vars"]["font-body"]}'
        theme["vars"]["font-heading"] = theme["vars"]["font-body"]
    if style.get("heading_font"):
        theme["vars"]["font-heading"] = f'{style["heading_font"]}, {DEFAULT["vars"]["font-heading"]}'
    if style.get("accent"):
        theme["vars"].pop("on-accent", None)
    google = style.get("google_fonts") or []
    if google:
        theme["font_links"] = google_font_links(
            {"typography": {"fonts": [{"family": f, "source": "google-fonts"} for f in google]}},
            {first_family(theme["vars"].get(k)) for k in ("font-body", "font-heading")})
    if style.get("logo"):
        theme["logo"] = _data_uri(os.path.join(base_dir, style["logo"]))
    return add_balance(make_safe(theme)) if theme["brand"] else make_safe(theme)


def default():
    return {"name": "Default", "vars": dict(DEFAULT["vars"]), "logo": None, "notes": [], "brand": False, "font_links": []}


def alpine(company=None, letters=None):
    """The Alpine look, with the company's name and initials when they are known. No name: no mark, never a made-up one."""
    theme = {"name": ALPINE["name"], "vars": dict(ALPINE["vars"]), "logo": None, "notes": [], "brand": True,
             "font_links": [], "fonts": ALPINE["fonts"], "company": (company or "").strip(), "initials": ""}
    if theme["company"]:
        theme["initials"] = initials(theme["company"]) if letters is None else letters.strip()[:3]
    return add_balance(make_safe(theme), ALPINE["colours"], ALPINE["bright"])


# ---------- company initials, for a page without a logo ----------

LEGAL_ENDINGS = {"inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "llc", "llp", "plc", "pty",
                 "gmbh", "ag", "kg", "se", "sa", "sas", "sarl", "srl", "spa", "bv", "nv", "ab", "as", "aps", "oy", "doo", "dd",
                 "kft", "sro"}
ARTICLES = {"the", "der", "die", "das"}
SMALL_WORDS = ARTICLES | {"and", "of", "for", "de", "du", "la", "le", "et", "und", "y", "e", "i"}
# Pairs people read as something else (Nazi signs, insults, toilets, illness): such a name gets one letter.
AVOID = {"SS", "SA", "HH", "KK", "KKK", "WC", "PP", "BS", "BO", "FU", "VD", "STD", "ASS"}


def initials(name):
    """One or two letters for a company name, the way other platforms do it when there is no logo.

    Two words or more: the first letter of the first two that matter. One word: one letter.
    A short name in capitals (IBM, 3M) stays as people know it. Nothing usable, such as only an emoji: "".
    """
    words = []
    for raw in re.split(r"[\s&+,\-\u2013\u2014]+", unicodedata.normalize("NFC", re.sub(r"\([^)]*\)", " ", name or ""))):
        word = "".join(c for c in raw if unicodedata.category(c)[0] in "LNM")
        if word:
            words.append(word)
    while len(words) > 1 and words[-1].lower() in LEGAL_ENDINGS:
        words.pop()
    if len(words) > 1 and words[0].lower() in ARTICLES:
        words = words[1:]
    words = words[:1] + [w for w in words[1:] if w.lower() not in SMALL_WORDS]
    if not words:
        return ""
    if 2 <= len(words[0]) <= 3 and words[0].isupper():
        return words[0]
    out = "".join(w[0] for w in words[:2]).upper()
    return out[:1] if out in AVOID else out


def brand_mark(theme):
    """What stands at the top left of the page: the brand's logo, or the company's initials next to its name, or nothing."""
    if theme.get("logo"):
        return f'<img class="logo" src="{theme["logo"]}" alt="">'
    if not theme.get("company"):
        return ""
    letters = theme.get("initials") or ""
    mark = f'<span class="co-mark n{len(letters)}" aria-hidden="true">{html.escape(letters)}</span>' if letters else ""
    return f'<div class="co">{mark}<span class="co-name">{html.escape(theme["company"])}</span></div>'


def add_balance(theme, colours=(), bright=None):
    """Colours for a 60-30-10 page: the light background, then a tint of the primary for bands, then the accent.

    The tint is a pale brand colour in the primary's hue when the brand has one, else it is mixed from the primary.
    `bright` is the accent of the brand's dark theme. Many brands darken their accent for text on light pages;
    fills (rules, marks, bars) take the bright one and the darker one stays for links.
    The verdict badge is the primary colour with the call in the accent; where that is hard to read, the call is light or dark.
    """
    v = theme["vars"]

    def fits(c):
        return contrast(v["bg"], c) >= 1.15 and contrast(v["text"], c) >= 7 and contrast(v["muted"], c) >= 4.5

    pale = [c for c in colours if same_family(c, v["primary"])] + [mix(v["primary"], v["bg"], s) for s in (.12, .08)]
    v["tint"] = next((c for c in pale if fits(c)), v["surface"])
    # Quiet text and lines that sit on the tint: 7:1 for the text, and lines you can see
    v["muted-on-tint"] = next((c for c in (mix(v["text"], v["muted"], s) for s in (0, .25, .5, .75)) if contrast(c, v["tint"]) >= 7), v["text"])
    v["line-on-tint"] = next((c for c in (mix(ink, v["tint"], s) for ink in (v["primary"], v["text"]) for s in (.25, .35, .45)) if contrast(c, v["tint"]) >= 1.6), v["muted"])
    if is_hex(bright or "") and same_family(bright, v["accent"]):
        on = max((v["text"], v["bg"]), key=lambda c: contrast(c, bright))
        if contrast(on, bright) >= 4.5:
            v["accent"], v["on-accent"] = bright, on
    v["on-primary"] = max((v["bg"], v["text"], "#FBFBF9", "#111111"), key=lambda c: contrast(c, v["primary"]))
    v["badge-ink"] = v["accent"] if contrast(v["accent"], v["primary"]) >= 4.5 else v["on-primary"]

    # A middle shade between the tint and the primary, for labels: the brand's own when it has one
    # (never a shade of the accent, which marks what needs attention)
    def ink(c):
        return max((v["bg"], v["text"], "#FBFBF9", "#111111"), key=lambda t: contrast(t, c))

    middle = [c for c in colours if same_family(c, v["primary"]) and not same_family(c, v["accent"])
              and 3 <= contrast(c, v["bg"]) < contrast(v["primary"], v["bg"])]
    middle += [mix(v["primary"], v["bg"], s) for s in (.68, .75, .85)]
    v["shade"] = next((c for c in middle if contrast(ink(c), c) >= 4.5), v["primary"])
    v["on-shade"] = ink(v["shade"])
    return theme


def make_safe(theme):
    """Keep the page readable: swap colours that fail contrast for the default ones, and say why."""
    v, d = theme["vars"], DEFAULT["vars"]
    for key in ("bg", "surface", "border", "text", "muted", "primary", "accent"):
        if not is_hex(v.get(key, "")):
            theme["notes"].append(f"{key}: {v.get(key)!r} is not a hex colour, used the default")
            v[key] = d[key]
    if contrast(v["text"], v["bg"]) < 7 and contrast(v["text"], v["bg"]) < contrast(d["text"], v["bg"]):
        if contrast(v["text"], v["bg"]) < 4.5:
            theme["notes"].append(f"text {v['text']} on {v['bg']} is hard to read, used {d['text']}")
            v["text"] = d["text"]
    if contrast(v["bg"], d["text"]) < 4.5:
        theme["notes"].append(f"background {v['bg']} is too dark for a printed document, used the default background")
        v["bg"], v["surface"], v["border"] = d["bg"], d["surface"], d["border"]
    if contrast(v["muted"], v["bg"]) < 4.5:
        theme["notes"].append(f"muted text {v['muted']} on {v['bg']} is under 4.5:1, used {d['muted']}")
        v["muted"] = d["muted"]
    if contrast(v["muted"], v["surface"]) < 4.5:
        v["surface"] = d["surface"]
    if contrast(v["primary"], v["bg"]) < 3:
        theme["notes"].append(f"primary {v['primary']} on {v['bg']} is under 3:1, used the text colour for headings")
        v["primary"] = v["text"]
    # The accent is used two ways. As a fill (verdict badge, rules, marks) it keeps the brand colour, with
    # on-accent text that reads on it. As text (links) it is used only where it passes 4.5:1.
    if contrast(v["accent"], v["bg"]) >= 4.5:
        v["accent-ink"] = v["accent"]
    else:
        v["accent-ink"] = v["primary"] if contrast(v["primary"], v["bg"]) >= 4.5 else v["text"]
        theme["notes"].append(f"accent {v['accent']} is under 4.5:1 as text on {v['bg']}: kept as a fill colour, links use {v['accent-ink']}")
    on = v.get("on-accent")
    if not is_hex(on or "") or contrast(on, v["accent"]) < 4.5:
        v["on-accent"] = max((v["text"], v["bg"], "#111111", "#FBFBF9"), key=lambda c: contrast(c, v["accent"]))
    return theme


# Fonts shipped with the skill (SIL Open Font License, see assets/fonts). They are embedded only
# when a theme actually uses them as its first choice, so brand packs keep their own faces.
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
BUNDLED_FONTS = {
    "IBM Plex Sans": [("ibm-plex-sans-latin.woff2", "400 600")],
    "Piazzolla": [("piazzolla-600-latin.woff2", "600")],
}


def first_family(stack):
    return (stack or "").split(",")[0].strip().strip('"\'')


def font_faces(theme):
    """@font-face rules, as data URIs, for the bundled fonts this theme leads with."""
    wanted = {first_family(theme["vars"].get(k)) for k in ("font-body", "font-heading")}
    out = []
    fonts = dict(BUNDLED_FONTS, **theme.get("fonts", {}))
    for family in sorted(wanted & set(fonts)):
        for fname, weight, *stretch in fonts[family]:
            path = os.path.join(FONT_DIR, fname)
            if not os.path.isfile(path):
                continue
            with open(path, "rb") as fh:
                data = base64.b64encode(fh.read()).decode()
            out.append(f'@font-face{{font-family:"{family}";src:url(data:font/woff2;base64,{data}) format("woff2");'
                       f'font-weight:{weight};{f"font-stretch:{stretch[0]};" if stretch else ""}font-style:normal;font-display:swap;}}')
    return "\n".join(out)


def resolve(brand=None, style=None, base_dir=".", look=None, company=None, letters=None):
    if look == "alpine":
        return alpine(company, letters)
    if brand:
        return from_brand_pack(brand)
    if style:
        return from_style(style, base_dir)
    return default()


def main(argv=None):
    """List the installed brand packs, so the user can choose: name, version and the folder to pass to --brand."""
    ap = argparse.ArgumentParser(description="List the brand-system packs in one or more skills folders")
    ap.add_argument("folders", nargs="+", help="a folder that holds skills, or a pack itself")
    packs = find_brand_packs(ap.parse_args(argv).folders)
    for folder in packs:
        try:
            with open(os.path.join(folder, "brand.json"), encoding="utf-8") as fh:
                brand = json.load(fh).get("brand") or {}
        except (ValueError, AttributeError) as e:
            print(f"skipped {folder}: brand.json can't be read ({e})", file=sys.stderr)
            continue
        name = brand.get("name") or os.path.basename(os.path.normpath(folder))
        print("\t".join([name, f"v{brand['version']}" if brand.get("version") else "no version", folder]))
    if not packs:
        print("no brand packs found")


if __name__ == "__main__":
    main()
