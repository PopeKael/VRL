"""Bounded, read-only extraction of image and companion metadata."""
import base64
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from PIL import ExifTags, Image, ImageOps, IptcImagePlugin

MAX_SIDECAR = 256 * 1024
SIDECAR_EXTENSIONS = (".json", ".xmp", ".txt")


def display_text(value):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", value).strip()


def safe_value(value, depth=0):
    if depth > 5:
        return "[nested value]"
    if isinstance(value, bytes):
        value = value[:4096]
        encoding = "utf-16" if value.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8"
        return display_text(value.decode(encoding, errors="replace"))
    if isinstance(value, str):
        return display_text(value[:65536])
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    if isinstance(value, dict):
        return {str(k)[:120]: safe_value(v, depth+1) for k, v in list(value.items())[:150]}
    if isinstance(value, (list, tuple)):
        return [safe_value(v, depth+1) for v in value[:150]]
    return str(value)[:200]


def xmp_fields(text):
    if not isinstance(text, str) or len(text) > 65536 or re.search(r"<!\s*(DOCTYPE|ENTITY)", text, re.I):
        return {}
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return {}
    ns = "{http://purl.org/dc/elements/1.1/}"
    result = {}
    for name in ("title", "description", "subject"):
        nodes = list(root.iter(ns + name))
        values = []
        for node in nodes:
            values.extend(t.strip() for t in node.itertext() if t.strip())
        if values:
            result[name] = values if name == "subject" else values[0]
    return result


def parse_sidecar(name, data):
    if not isinstance(name, str) or Path(name).suffix.lower() not in SIDECAR_EXTENSIONS:
        raise ValueError("Sidecars must be JSON, XMP or TXT.")
    if len(data) > MAX_SIDECAR:
        raise ValueError("Sidecar exceeds 256 KiB.")
    text = data.decode("utf-8-sig", errors="replace")
    if name.lower().endswith(".json"):
        try:
            content = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON sidecar.") from exc
        return {"name":Path(name).name, "format":"json", "content":safe_value(content), "raw":text}
    return {"name":Path(name).name, "format":Path(name).suffix.lower()[1:], "content":text}


def inspect(data, filename, sidecars=(), directory=""):
    """Return source facts, editable suggestions and their origins."""
    facts = {"filename":Path(str(filename).replace("\\", "/")).name, "directory":str(directory)[:300],
             "embedded":{}, "sidecars":[]}
    with Image.open(io.BytesIO(data)) as im:
        facts.update(format=im.format, width=im.width, height=im.height)
        exif = im.getexif()
        if exif:
            values = {ExifTags.TAGS.get(k, str(k)):safe_value(v) for k,v in exif.items()
                      if k not in (34665, 34853, 40965)}
            for ifd, label in ((34665, "ExifIFD"), (34853, "GPSIFD")):
                try:
                    nested = exif.get_ifd(ifd)
                    if nested:
                        names = ExifTags.GPSTAGS if ifd == 34853 else ExifTags.TAGS
                        values[label] = {names.get(k, str(k)):safe_value(v) for k,v in nested.items()}
                except (KeyError, TypeError, ValueError, OSError):
                    pass
            facts["embedded"]["exif"] = values
        try:
            iptc = IptcImagePlugin.getiptcinfo(im) or {}
        except (OSError, SyntaxError, ValueError):
            iptc = {}
        iptc_names = {(2,5):"title", (2,105):"headline", (2,120):"description", (2,25):"subject",
                      (2,80):"creator", (2,116):"copyright"}
        iptc = {iptc_names.get(k, str(k)):safe_value(v) for k,v in iptc.items()}
        if iptc:
            facts["embedded"]["iptc"] = iptc
        xmp = im.info.get("xmp") or im.info.get("XML:com.adobe.xmp")
        if isinstance(xmp, bytes):
            xmp = xmp.decode("utf-8", errors="replace")
        if isinstance(xmp, str):
            facts["embedded"]["xmp"] = {"raw":xmp[:65536], "fields":xmp_fields(xmp)}
        text = {k:safe_value(v) for k,v in im.info.items()
                if isinstance(v, str) and k not in ("XML:com.adobe.xmp", "xmp")}
        if text:
            facts["embedded"]["text"] = text
        preview = ImageOps.exif_transpose(im).convert("RGB")
        facts["display_width"], facts["display_height"] = preview.size
        preview.thumbnail((480, 360))
        buf = io.BytesIO()
        preview.save(buf, "JPEG", quality=82)
    facts["sidecars"] = list(sidecars)
    embedded = facts["embedded"]
    xmp = embedded.get("xmp", {}).get("fields", {})
    side_xmp = next((xmp_fields(s["content"]) for s in sidecars if s["format"] == "xmp"), {})
    iptc = embedded.get("iptc", {})
    exif = embedded.get("exif", {})
    text = embedded.get("text", {})
    suggestions, sources = {}, {}
    def choose(field, candidates, fallback):
        for value, source in candidates:
            if isinstance(value, str) and value.strip():
                suggestions[field], sources[field] = display_text(value)[:4000], source
                return
        suggestions[field], sources[field] = fallback, "suggestion"
    side = [s["content"] for s in sidecars if s["format"] == "json" and isinstance(s["content"], dict)]
    side = side[0] if side else {}
    stem = Path(facts["filename"]).stem
    clean_stem = re.sub(r"[_-]+", " ", stem).strip()
    folder = Path(str(directory).replace("\\", "/")).name
    generic = {"", ".", "photos", "images", "uploads", "pictures", "assets"}
    fallback_description = (f"{clean_stem} · {folder}" if folder.casefold() not in generic else clean_stem)
    choose("title", [(xmp.get("title"),"XMP"), (iptc.get("title"),"IPTC"), (iptc.get("headline"),"IPTC"),
                     (exif.get("ImageDescription"),"EXIF"), (text.get("Title"),"embedded text"),
                     (side_xmp.get("title") or side.get("title") or side.get("name"),"sidecar")], clean_stem or "Untitled")
    side_text = next((s["content"] for s in sidecars if s["format"] == "txt"), "")
    choose("description", [(xmp.get("description"),"XMP"), (iptc.get("description"),"IPTC"),
                           (text.get("Description"),"embedded text"), (side_xmp.get("description") or side.get("description") or side_text,"sidecar")], fallback_description)
    subject = xmp.get("subject") or iptc.get("subject") or text.get("Keywords") or side_xmp.get("subject") or side.get("tags")
    if isinstance(subject, str):
        subject = [s.strip() for s in re.split(r"[,;]", subject) if s.strip()]
    if isinstance(subject, list) and all(isinstance(v, str) for v in subject):
        suggestions["tags"], sources["tags"] = subject[:50], "embedded or sidecar keywords"
    else:
        suggestions["tags"], sources["tags"] = ([folder], "directory suggestion") if folder.casefold() not in generic else ([], "suggestion")
    suggestions["provenance"] = {}
    generation = {k:v for k,v in text.items() if k.casefold() in
                  ("parameters", "prompt", "workflow", "negative_prompt", "generation", "software")}
    if generation:
        suggestions["provenance"]["generation"] = generation
    if exif.get("Software"):
        suggestions["provenance"]["software"] = exif["Software"]
    if side:
        suggestions["provenance"]["sidecar"] = side
    if len(json.dumps(suggestions["provenance"], ensure_ascii=False)) > 90000:
        suggestions["provenance"] = {"note":"Full source metadata retained in the inspection record."}
    sources["provenance"] = "embedded metadata / sidecar" if suggestions["provenance"] else "suggestion"
    suggestions["provenance"].update({"source_filename":facts["filename"]})
    if directory:
        suggestions["provenance"]["source_directory"] = str(directory)[:300]
    generated_sidecar = any(k in side for k in ("parameters", "prompt", "workflow", "negative_prompt", "seed", "model"))
    suggestions["origin"] = "generated" if generated_sidecar or any(k.casefold() in ("parameters", "prompt", "workflow") for k in generation) else (
        "photograph" if exif.get("Make") and exif.get("Model") else "other")
    sources["origin"] = "suggestion from metadata" if suggestions["origin"] != "other" else "suggestion"
    suggestions["purpose"], sources["purpose"] = "unspecified", "suggestion"
    return {"facts":facts, "suggestions":suggestions, "sources":sources,
            "thumbnail":base64.b64encode(buf.getvalue()).decode("ascii")}
