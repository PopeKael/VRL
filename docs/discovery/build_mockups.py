"""Generate static Ariadne-style concept boards. All artwork and data are synthetic."""
from html import escape
from pathlib import Path

OUT = Path(__file__).parent / "mockups"
OUT.mkdir(exist_ok=True)
parts = []
ink, muted, teal, line = "#e9f3f4", "#96acb8", "#69d5d2", "#294653"
panel, dark = "#0b1d28", "#07131e"
gold, violet, green = "#e1b879", "#bc83e6", "#76dda4"
serial = 0


def rect(x, y, w, h, fill=panel, stroke="none", r=12):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}"/>')


def text(x, y, value, size=16, color=ink, weight=400, anchor="start"):
    parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


def button(x, y, w, label, primary=False):
    rect(x, y, w, 37, teal if primary else "#122e39", "none" if primary else line, 8)
    text(x+w/2, y+24, label, 14, "#071720" if primary else ink, 700, "middle")


def badge(x, y, label, color=teal, width=100):
    rect(x, y, width, 26, "#102630", color, 13)
    text(x+width/2, y+18, label, 12, color, 700, "middle")


def field(x, y, w, label, value):
    text(x, y, label, 13, muted, 650)
    rect(x, y+9, w, 38, dark, line, 7)
    text(x+12, y+34, value, 15)


def art(x, y, w, h, kind=0):
    global serial
    serial += 1
    cid = f"clip{serial}"
    palettes = [("#294b67","#d89b76","#466a70","#254a52"),
                ("#40345d","#d99279","#655779","#342f51"),
                ("#25485a","#82b4ad","#436f72","#243c51"),
                ("#49392d","#b58b61","#715942","#392d37")]
    a,b,c,d = palettes[kind % 4]
    parts.append(f'<defs><clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7"/></clipPath>'
                 f'<linearGradient id="g{serial}" x2="0" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>'
                 f'<g clip-path="url(#{cid})"><svg x="{x}" y="{y}" width="{w}" height="{h}" viewBox="0 0 400 240" preserveAspectRatio="xMidYMid slice">')
    parts.append(f'<rect width="400" height="240" fill="url(#g{serial})"/>')
    if kind % 5 == 1:
        parts.append(f'<circle cx="200" cy="78" r="38" fill="{b}"/><path d="M115 240 Q120 143 200 130 Q280 143 285 240Z" fill="{d}"/>'
                     f'<path d="M164 70 Q165 24 205 28 Q246 30 241 86 L230 112 Q205 137 175 104Z" fill="{c}"/>')
    elif kind % 5 == 2:
        parts.append(f'<path d="M100 80 L207 37 L300 84 L198 132Z" fill="{b}"/>'
                     f'<path d="M100 80 L198 132 L198 205 L100 150Z" fill="{c}"/>'
                     f'<path d="M198 132 L300 84 L300 159 L198 205Z" fill="{d}"/>')
    else:
        parts.append(f'<circle cx="306" cy="55" r="22" fill="{b}"/>'
                     f'<path d="M0 151 L56 90 L104 136 L185 65 L257 140 L323 95 L400 148 V240 H0Z" fill="{c}"/>'
                     f'<path d="M0 174 L73 124 L150 177 L226 115 L310 175 L400 136 V240 H0Z" fill="{d}"/>'
                     f'<path d="M0 205 Q90 157 175 201 T400 178 V240 H0Z" fill="{a}"/>')
    parts.append('</svg></g>')


def base(active="Create"):
    parts.clear()
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="900" viewBox="0 0 1600 900" font-family="Segoe UI,Arial,sans-serif">')
    rect(0, 0, 1600, 900, "#050e19", r=0)
    # Quiet circuit pattern echoes the Ariadne shell.
    for x in range(0, 1600, 80):
        parts.append(f'<path d="M{x} 68 v40 h24 v32 h32" fill="none" stroke="#102535" opacity=".55"/>')
    rect(0, 0, 1600, 64, "#040c16", r=0)
    rect(28, 15, 34, 34, "#102c36", teal, 10)
    text(45, 39, "◇", 22, teal, 700, "middle")
    text(74, 33, "Ariadne", 17, ink, 700)
    text(74, 47, "LOCAL PRODUCTION SYSTEM", 9, muted, 650)
    for i, item in enumerate(["Home","Chat","Create","Vault","Tools","Workshop","Model Lab","System","About"]):
        x = [235,292,342,414,469,524,611,703,775][i]
        if item == active:
            rect(x-8, 16, 65 if item == "Create" else 60, 32, "#12313b", r=8)
        text(x, 37, item, 14, ink if item == active else muted, 650)
    badge(1125, 19, "RUN · HERA", teal, 112)
    badge(1249, 19, "GPU · IDLE", teal, 110)
    badge(1371, 19, "SERVICES", teal, 91)
    text(1570, 38, "CONCEPT", 12, gold, 700, "end")


def heading(kicker, title, subtitle):
    text(80, 104, kicker, 12, teal, 750)
    text(80, 142, title, 34, ink, 700)
    text(80, 169, subtitle, 16, muted)


def save(name):
    text(80, 877, "ARIADNE  /  ARCHITECTURE CONCEPT  ·  Illustrative data", 12, muted, 600)
    parts.append('</svg>')
    (OUT / (name + ".svg")).write_text("".join(parts), encoding="utf-8")


def dashboard():
    base(); heading("PRODUCTION", "Create", "Local studios and reference assets")
    for x, title, desc, tag, color in [
        (80, "Visual Reference Library", "Approved production references and visual continuity.", "CURATED", teal),
        (810, "Image Reference Library", "Discover, classify and manage the physical archive.", "ARCHIVE", violet)]:
        rect(x, 194, 710, 115, "#102c36", color, 14)
        rect(x+18, 214, 49, 49, "#173942", color, 10)
        text(x+42, 248, "▧", 25, color, 700, "middle")
        text(x+81, 224, tag, 11, color, 700)
        text(x+81, 249, title, 23, ink, 700)
        text(x+81, 275, desc, 15, muted)
        button(x+588, 228, 104, "Open", True)
    text(80, 352, "STUDIOS", 12, teal, 700)
    text(80, 379, "Production studios", 23, ink, 700)
    for i, (name, desc, color, action) in enumerate([
        ("Music Studio","Song generation and projects.",gold,"Open music"),
        ("Image Studio","Managed image generation.",violet,"Start process"),
        ("Video Studio","Animate source images.",teal,"Start process"),
        ("Speech Studio","Transcription and speech.",gold,"Open studio")]):
        x = 80+i*365
        rect(x, 398, 345, 194, panel, line)
        rect(x+1, 399, 343, 3, color, r=0)
        text(x+16, 433, name, 19, ink, 700)
        text(x+16, 460, desc, 14, muted)
        button(x+16, 487, 123, action, True)
        text(x+16, 558, "▸ Runtime details", 14, teal)
    button(80, 620, 162, "Sequence projects")
    button(252, 620, 142, "Open Workshop")
    text(80, 697, "Design intent", 17, ink, 700)
    text(80, 723, "Two independent library entry points. Studio controls, health and GPU ownership stay in their existing locations.", 16, muted)
    save("01-create")


def browse():
    base(); heading("CREATE / IMAGE REFERENCE LIBRARY", "Image Reference Library", "Discover the archive and review incoming images.")
    rect(80, 194, 245, 625, panel, line)
    text(98, 225, "Library views", 19, ink, 700)
    for i, label in enumerate(["Browse archive", "Inbox", "Review queue", "Bulk jobs"]):
        y=245+i*42
        if i==0: rect(94, y, 216, 36, "#153642", line, 7)
        text(108, y+24, label, 15, teal if i==0 else muted, 650)
    text(98, 460, "SOURCE", 11, teal, 700)
    text(98, 487, "PhotoLibrary", 15, ink)
    text(98, 513, "Read-only discovery", 13, muted)
    field(348, 211, 580, "Search archive", "mountain landscape")
    button(943, 220, 115, "Filters")
    button(1070, 220, 126, "Date order")
    text(348, 297, "Illustrative results  ·  8 shown", 15, muted)
    labels=["Mountain valley","Portrait study","Ceramic prop","Coastal ridge",
            "Evening hills","Character study","Stone chamber","Forest scene"]
    for i, label in enumerate(labels):
        x=348+(i%4)*294; y=315+(i//4)*232
        rect(x, y, 279, 217, panel, line)
        art(x+9, y+9, 261, 142, [0,1,2,3,4,6,7,8][i])
        text(x+12, y+174, label, 16, ink, 700)
        text(x+12, y+197, "Archive  ·  Indexed", 13, muted)
    save("02-browse")


def review():
    base(); heading("IRL / REVIEW QUEUE", "Review image", "Inspect the source and choose which suggestions to accept.")
    rect(80, 194, 690, 590, panel, line)
    art(99, 215, 652, 377, 0)
    text(100, 627, "Incoming image  ·  landscape", 20, ink, 700)
    text(100, 657, "Source: Image Inbox  /  pending filing", 15, muted)
    text(100, 684, "Original preserved until verification", 15, green)
    rect(790, 194, 730, 590, panel, line)
    text(811, 230, "Suggested classification", 22, ink, 700)
    badge(1300, 208, "AI DRAFT", violet, 118)
    field(811, 268, 335, "Category", "Environments")
    field(1161, 268, 335, "Subcategory", "Mountain landscape")
    field(811, 340, 685, "Description", "Mountain valley at dusk")
    field(811, 412, 685, "Tags", "mountains, valley, dusk")
    text(811, 501, "Alternatives", 15, ink, 700)
    text(811, 527, "Landscape 0.82  ·  Location 0.61  ·  illustrative model scores", 15, muted)
    text(811, 560, "Reason: visible ridgelines and a setting sun.", 15, muted)
    text(811, 598, "Destination preview", 15, ink, 700)
    text(811, 623, "PhotoLibrary / 2026 / 07 / 2026-07-18-…", 15, teal)
    button(811, 666, 155, "Accept & queue", True)
    button(980, 666, 112, "Edit")
    button(1104, 666, 112, "Defer")
    text(811, 742, "No file moves until the filing policy allows it.", 14, muted)
    save("03-review")


def jobs():
    base(); heading("IRL / BULK JOBS", "Processing jobs", "Review progress, resource admission and recoverable checkpoints.")
    rect(80, 192, 1440, 85, panel, line)
    text(100, 222, "GPU admission", 17, ink, 700)
    text(100, 250, "Waiting jobs yield to active production workloads.", 15, muted)
    badge(1320, 216, "HOST OWNED", teal, 170)
    for i,(name,state,progress,detail) in enumerate([
        ("Archive analysis · 500 images","Paused",.62,"310 / 500 analysed · checkpoint saved"),
        ("Inbox review · 100 images","Awaiting review",1,"100 / 100 analysed · 14 need review"),
        ("Duplicate scan · selected folder","Queued",0,"Waiting for admission")]):
        y=298+i*145
        rect(80, y, 1440, 129, panel, line)
        text(100, y+32, name, 19, ink, 700)
        badge(1130, y+14, state, gold if i==0 else teal, 160)
        rect(100, y+48, 820, 8, "#17333e", r=4)
        if progress: rect(100, y+48, 820*progress, 8, teal, r=4)
        text(100, y+85, detail, 15, muted)
        button(940, y+65, 105, "Details")
        button(1055, y+65, 113, "Resume" if i==0 else "Review" if i==1 else "Pause", True)
        button(1180, y+65, 112, "Cancel")
    save("04-jobs")


def discovery():
    base(); heading("VRL / DISCOVER FROM IRL", "Select a production reference", "Find an archive asset and import a durable, reviewed copy.")
    field(80, 213, 650, "Search IRL", "mountain valley")
    button(750, 222, 115, "Filters")
    rect(80, 280, 775, 520, panel, line)
    for i in range(4):
        x=97+(i%2)*375; y=299+(i//2)*242
        rect(x, y, 356, 226, "#102630", teal if i==0 else line)
        art(x+8, y+8, 340, 157, i*3)
        text(x+12, y+188, ["Mountain valley","Portrait study","Coastal ridge","Forest scene"][i], 16, ink, 700)
        text(x+12, y+211, "IRL  ·  Selected" if i==0 else "IRL  ·  Indexed", 13, teal if i==0 else muted)
    rect(879, 194, 641, 606, panel, line)
    text(899, 230, "Import to VRL", 22, ink, 700)
    field(899, 270, 595, "Reference identity", "New reference or existing identity")
    field(899, 344, 595, "Category", "Environments")
    field(899, 418, 595, "Reference name", "Mountain valley")
    text(899, 507, "Import behaviour", 16, ink, 700)
    text(899, 533, "Copy selected bytes into VRL managed storage.", 15, muted)
    text(899, 558, "Retain IRL ID, source hash and import timestamp.", 15, muted)
    text(899, 583, "Approval remains a separate VRL decision.", 15, muted)
    button(899, 626, 166, "Import for review", True)
    button(1078, 626, 105, "Cancel")
    save("05-discovery")


if __name__ == "__main__":
    dashboard(); browse(); review(); jobs(); discovery()
