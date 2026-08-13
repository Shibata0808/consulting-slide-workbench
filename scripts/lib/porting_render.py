#!/usr/bin/env python3
"""Porting Track renderer backend for consulting-slide-workbench.

Consumes the shape records emitted by porting-artifact-tool.mjs and renders
either a PNG (Pillow) or an editable .pptx (python-pptx). Replaces the
@oai/artifact-tool native renderer, which is a Codex-internal package and is
not installable in this environment.

Job JSON (via argv[1] file):
  {"mode":"png","out":..,"scale":1.5,"slideSize":{"width":1920,"height":1080},
   "background":"#FFFFFF","shapes":[record,...]}
  {"mode":"pptx","out":..,"slideSize":{...},"slides":[{"background":..,"shapes":[...]}]}

record = {geometry,name,bbox:[x,y,w,h],fillColor,lineColor,lineWidth,
          text?, resolvedTextStyle?:{fontSize,color,bold,alignment,
          verticalAlignment,insets,wrap}}
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---- fonts ----
def _find(paths):
    for p in paths:
        if Path(p).exists():
            return p
    return None

JP_REG = _find([
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
])
JP_BOLD = _find([
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
]) or JP_REG

_fc = {}
def font(px, bold):
    key = (int(px), bool(bold))
    if key not in _fc:
        _fc[key] = ImageFont.truetype(JP_BOLD if bold else JP_REG, max(6, int(px)))
    return _fc[key]

def hex2rgb(c, default=None):
    if not c or c == "none":
        return default
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except Exception:
        return default

# ---- PNG rendering ----
def wrap_text(draw, text, fnt, maxw):
    out = []
    for para in str(text).split("\n"):
        if para == "":
            out.append("")
            continue
        line = ""
        for ch in para:
            if not line or draw.textlength(line + ch, font=fnt) <= maxw:
                line += ch
            else:
                out.append(line)
                line = ch
        out.append(line)
    return out

def draw_geometry(d, geom, x, y, w, h, fill, line, lw):
    x2, y2 = x + w, y + h
    mid = y + h / 2
    cx = x + w / 2
    if geom in ("rect", "roundRect", "line"):
        d.rectangle([x, y, x2, y2], fill=fill, outline=line, width=max(1, lw) if line else 0)
    elif geom == "ellipse":
        d.ellipse([x, y, x2, y2], fill=fill, outline=line, width=max(1, lw) if line else 0)
    elif geom == "rightArrow":
        # arrowhead depth scales with height, not width (clean at any aspect)
        head = min(w * 0.5, h * 0.9)
        ax = x2 - head
        sh = h * 0.28  # shaft half-inset top/bottom
        pts = [(x, y + sh), (ax, y + sh), (ax, y), (x2, mid), (ax, y2), (ax, y2 - sh), (x, y2 - sh)]
        d.polygon(pts, fill=fill, outline=line)
    elif geom == "downArrow":
        head = min(h * 0.5, w * 0.9)
        ay = y2 - head
        si = w * 0.28
        pts = [(x + si, y), (x2 - si, y), (x2 - si, ay), (x2, ay), (cx, y2), (x, ay), (x + si, ay)]
        d.polygon(pts, fill=fill, outline=line)
    elif geom == "homePlate":  # chevron banner: flat left, pointed right
        depth = min(w * 0.45, h * 0.6)
        notch = x2 - depth
        pts = [(x, y), (notch, y), (x2, mid), (notch, y2), (x, y2)]
        d.polygon(pts, fill=fill, outline=line)
    else:
        d.rectangle([x, y, x2, y2], fill=fill, outline=line, width=max(1, lw) if line else 0)

def draw_connector(d, r, scale):
    x1, y1 = [v * scale for v in r["p1"]]
    x2, y2 = [v * scale for v in r["p2"]]
    col = hex2rgb(r.get("lineColor"), (168, 184, 199)) or (168, 184, 199)
    lw = max(1, int(round(r.get("lineWidth", 1.5) * scale)))
    if r.get("connectorKind") == "elbow" and abs(x2 - x1) > 2 and abs(y2 - y1) > 2:
        mx = (x1 + x2) / 2
        d.line([(x1, y1), (mx, y1), (mx, y2), (x2, y2)], fill=col, width=lw)
    else:
        d.line([(x1, y1), (x2, y2)], fill=col, width=lw)
    if r.get("arrow"):
        a = 6 * scale
        side = r.get("toSide", "left")
        if side == "left":
            pts = [(x2, y2), (x2 - a, y2 - a * 0.7), (x2 - a, y2 + a * 0.7)]
        elif side == "right":
            pts = [(x2, y2), (x2 + a, y2 - a * 0.7), (x2 + a, y2 + a * 0.7)]
        elif side == "top":
            pts = [(x2, y2), (x2 - a * 0.7, y2 - a), (x2 + a * 0.7, y2 - a)]
        else:
            pts = [(x2, y2), (x2 - a * 0.7, y2 + a), (x2 + a * 0.7, y2 + a)]
        d.polygon(pts, fill=col)

def render_png(job):
    ss = job["slideSize"]
    req_scale = job.get("scale", 1.0)
    SS = 2  # supersample factor for antialiased edges (arrows/chevrons/connectors)
    scale = req_scale * SS
    out_w = int(ss["width"] * req_scale)
    out_h = int(ss["height"] * req_scale)
    W = int(ss["width"] * scale)
    H = int(ss["height"] * scale)
    bg = hex2rgb(job.get("background"), (255, 255, 255)) or (255, 255, 255)
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    for r in job["shapes"]:
        if r.get("kind") == "connector" or r.get("geometry") == "connector":
            draw_connector(d, r, scale)
            continue
        x, y, w, h = [v * scale for v in r["bbox"]]
        if r.get("geometry") == "line" and w > 2 and h > 2:
            col = hex2rgb(r.get("lineColor"), (168, 184, 199)) or (168, 184, 199)
            lw = max(1, int(round(r.get("lineWidth", 1) * scale)))
            if r.get("verticalFlip"):
                d.line([(x, y + h), (x + w, y)], fill=col, width=lw)
            else:
                d.line([(x, y), (x + w, y + h)], fill=col, width=lw)
            continue
        fill = hex2rgb(r.get("fillColor"))
        line = hex2rgb(r.get("lineColor"))
        lw = int(round(r.get("lineWidth", 1) * scale)) or 1
        draw_geometry(d, r.get("geometry", "rect"), x, y, w, h, fill, line, lw)
        txt = r.get("text")
        if txt is None or txt == "":
            continue
        st = r.get("resolvedTextStyle") or {}
        ins = st.get("insets") or {}
        px = (st.get("fontSize", 16)) * scale
        bold = bool(st.get("bold"))
        col = hex2rgb(st.get("color"), (23, 34, 53)) or (23, 34, 53)
        fnt = font(px, bold)
        il = ins.get("left", 9) * scale
        ir = ins.get("right", 9) * scale
        it = ins.get("top", 7) * scale
        ib = ins.get("bottom", 7) * scale
        avail = max(1, w - il - ir)
        lines = wrap_text(d, txt, fnt, avail)
        lh = px * 1.25
        th = lh * len(lines)
        valign = st.get("verticalAlignment", "middle")
        if valign == "top":
            ty = y + it
        elif valign == "bottom":
            ty = y + h - ib - th
        else:
            ty = y + (h - th) / 2
        align = st.get("alignment", "left")
        for ln in lines:
            lw_px = d.textlength(ln, font=fnt)
            if align == "center":
                tx = x + (w - lw_px) / 2
            elif align == "right":
                tx = x + w - ir - lw_px
            else:
                tx = x + il
            d.text((tx, ty), ln, font=fnt, fill=col)
            ty += lh
    if SS != 1:
        img = img.resize((out_w, out_h), Image.LANCZOS)
    Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
    img.save(job["out"])

# ---- PPTX building ----
def build_pptx(job):
    from pptx import Presentation
    from pptx.util import Emu, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

    GEO = {
        "rect": MSO_SHAPE.RECTANGLE,
        "roundRect": MSO_SHAPE.ROUNDED_RECTANGLE,
        "line": MSO_SHAPE.RECTANGLE,
        "ellipse": MSO_SHAPE.OVAL,
        "rightArrow": MSO_SHAPE.RIGHT_ARROW,
        "downArrow": MSO_SHAPE.DOWN_ARROW,
        "homePlate": MSO_SHAPE.PENTAGON,
    }
    ALIGN = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER, "right": PP_ALIGN.RIGHT}
    ANCHOR = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE, "bottom": MSO_ANCHOR.BOTTOM}
    ss = job["slideSize"]
    EMU_PER_PX = 914400 / 96  # px at 96dpi

    def px(v):
        return Emu(int(round(v * EMU_PER_PX)))

    prs = Presentation()
    prs.slide_width = px(ss["width"])
    prs.slide_height = px(ss["height"])
    blank = prs.slide_layouts[6]
    for sl in job["slides"]:
        slide = prs.slides.add_slide(blank)
        bg = hex2rgb(sl.get("background"), (255, 255, 255))
        # background fill via slide background
        try:
            fill = slide.background.fill
            fill.solid()
            fill.fore_color.rgb = RGBColor(*bg)
        except Exception:
            pass
        for r in sl["shapes"]:
            if r.get("kind") == "connector" or r.get("geometry") == "connector":
                from pptx.enum.shapes import MSO_CONNECTOR
                x1, y1 = r["p1"]
                x2, y2 = r["p2"]
                cxn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,
                                                 px(x1), px(y1), px(x2), px(y2))
                lc = hex2rgb(r.get("lineColor"), (168, 184, 199))
                cxn.line.color.rgb = RGBColor(*lc)
                cxn.line.width = Pt(max(0.5, r.get("lineWidth", 1.5) * 0.75))
                continue
            x, y, w, h = r["bbox"]
            shp = slide.shapes.add_shape(GEO.get(r.get("geometry", "rect"), MSO_SHAPE.RECTANGLE),
                                         px(x), px(y), px(max(1, w)), px(max(1, h)))
            shp.shadow.inherit = False
            fc = hex2rgb(r.get("fillColor"))
            if fc is None:
                shp.fill.background()
            else:
                shp.fill.solid()
                shp.fill.fore_color.rgb = RGBColor(*fc)
            lc = hex2rgb(r.get("lineColor"))
            if lc is None:
                shp.line.fill.background()
            else:
                shp.line.color.rgb = RGBColor(*lc)
                shp.line.width = Pt(max(0.25, r.get("lineWidth", 1) * 0.75))
            txt = r.get("text")
            if txt is None or txt == "":
                shp.text_frame.text = ""
                continue
            st = r.get("resolvedTextStyle") or {}
            ins = st.get("insets") or {}
            tf = shp.text_frame
            tf.word_wrap = True
            tf.margin_left = px(ins.get("left", 9))
            tf.margin_right = px(ins.get("right", 9))
            tf.margin_top = px(ins.get("top", 7))
            tf.margin_bottom = px(ins.get("bottom", 7))
            tf.vertical_anchor = ANCHOR.get(st.get("verticalAlignment", "middle"), MSO_ANCHOR.MIDDLE)
            col = hex2rgb(st.get("color"), (23, 34, 53))
            for i, line in enumerate(str(txt).split("\n")):
                para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                para.alignment = ALIGN.get(st.get("alignment", "left"), PP_ALIGN.LEFT)
                run = para.add_run()
                run.text = line
                f = run.font
                f.size = Pt(st.get("fontSize", 16) * 0.75)  # px(96dpi)->pt
                f.bold = bool(st.get("bold"))
                f.name = "Noto Sans JP"
                if col:
                    f.color.rgb = RGBColor(*col)
    Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
    prs.save(job["out"])

def main():
    job = json.loads(Path(sys.argv[1]).read_text())
    if job["mode"] == "png":
        render_png(job)
    elif job["mode"] == "pptx":
        build_pptx(job)
    else:
        raise SystemExit("unknown mode " + job["mode"])

if __name__ == "__main__":
    main()
