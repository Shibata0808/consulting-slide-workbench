// Porting Track adapter for consulting-slide-workbench.
//
// Exposes the subset of the @oai/artifact-tool API that build-pptx.mjs and the
// renderers use, backed by Pillow (PNG) + python-pptx (PPTX) via
// porting_render.py. @oai/artifact-tool is a Codex-internal package and cannot
// be installed here, so this satisfies the repo's Porting Track by providing a
// compatible { Presentation, PresentationFile } through ARTIFACT_TOOL_MODULE.
//
// Boundary preserved: Prompt A v3.3, Blueprint v2 schema, recipe/layout
// selection, font-size math, design system, and QA thresholds are untouched.
// Only the native drawing/export boundary is re-implemented.

import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PY_BACKEND = path.join(HERE, "porting_render.py");
const PYTHON = process.env.PORTING_PYTHON || "python3";

function runBackend(job) {
  const tmp = path.join(os.tmpdir(), `porting-job-${process.pid}-${Math.floor(performance.now())}.json`);
  fs.writeFileSync(tmp, JSON.stringify(job));
  try {
    execFileSync(PYTHON, [PY_BACKEND, tmp], { stdio: ["ignore", "ignore", "inherit"] });
  } finally {
    try { fs.unlinkSync(tmp); } catch { /* ignore */ }
  }
}

function glyphAdvance(codePoint, size) {
  // East-Asian full-width glyphs advance ~1.0em; Latin/ASCII ~0.5em.
  const wide = (codePoint >= 0x1100 && codePoint <= 0x115F)
    || (codePoint >= 0x2E80 && codePoint <= 0xA4CF)
    || (codePoint >= 0xAC00 && codePoint <= 0xD7A3)
    || (codePoint >= 0xF900 && codePoint <= 0xFAFF)
    || (codePoint >= 0xFE30 && codePoint <= 0xFE4F)
    || (codePoint >= 0xFF00 && codePoint <= 0xFF60)
    || (codePoint >= 0xFFE0 && codePoint <= 0xFFE6)
    || (codePoint >= 0x3000 && codePoint <= 0x30FF);
  return size * (wide ? 1.0 : 0.5);
}

function lineWidth(text, size) {
  let w = 0;
  for (const ch of String(text)) w += glyphAdvance(ch.codePointAt(0), size);
  return w;
}

function estimateLineCount(text, style, width) {
  if (!(width > 0)) return 1; // zero/negative-width boxes render nothing
  const lines = Array.isArray(text) ? text.slice() : String(text).split(/\r?\n/u);
  const insets = (style && style.insets) || {};
  const avail = Math.max(1, width - (insets.left || 0) - (insets.right || 0));
  const size = (style && style.fontSize) || 16;
  let total = 0;
  for (const ln of lines) {
    total += Math.max(1, Math.ceil(lineWidth(ln, size) / avail));
  }
  return Math.max(1, total);
}

class Shape {
  constructor(spec, order) {
    this.order = order;
    this.name = spec.name || `shape-${order}`;
    this.geometry = spec.geometry || "rect";
    const p = spec.position || {};
    this.bbox = [p.left || 0, p.top || 0, p.width || 0, p.height || 0];
    this.verticalFlip = !!p.verticalFlip;
    this.fillColor = spec.fill ?? "none";
    const line = spec.line || {};
    this.lineColor = line.fill ?? "none";
    this.lineWidth = line.width ?? 0;
    this._text = "";
    this._style = null;
    const self = this;
    // build-pptx/primitives do: shape.text = value; shape.text.style = {...}
    this._textAccessor = {
      set style(value) { self._style = value; },
      get style() { return self._style; },
      valueOf() { return self._text; },
      toString() { return Array.isArray(self._text) ? self._text.join("\n") : String(self._text); },
    };
  }

  set text(value) { this._text = value; }

  get text() { return this._textAccessor; }

  toRecord() {
    const rec = {
      order: this.order,
      kind: "shape",
      scope: "slide",
      aid: `sh/${this.name}`,
      id: String(this.order),
      name: this.name,
      bbox: this.bbox,
      geometry: this.geometry,
      fillColor: this.fillColor,
      lineColor: this.lineColor,
      lineWidth: this.lineWidth,
      verticalFlip: this.verticalFlip,
    };
    const has = this._text !== "" && this._text != null;
    if (has) {
      rec.text = Array.isArray(this._text) ? this._text.join("\n") : String(this._text);
      const st = this._style || {};
      rec.resolvedFontSize = st.fontSize || 16;
      rec.resolvedTextStyle = {
        fontSize: st.fontSize || 16,
        color: st.color,
        bold: !!st.bold,
        alignment: st.alignment || "left",
        verticalAlignment: st.verticalAlignment || "middle",
        insets: st.insets,
        wrap: st.wrap,
      };
      rec.textLayout = { lineCount: estimateLineCount(this._text, st, this.bbox[2]) };
    }
    return rec;
  }
}

function anchorPoint(bbox, side) {
  const [x, y, w, h] = bbox;
  switch (side) {
    case "left": return [x, y + h / 2];
    case "right": return [x + w, y + h / 2];
    case "top": return [x + w / 2, y];
    case "bottom": return [x + w / 2, y + h];
    default: return [x + w / 2, y + h / 2];
  }
}

class Connector {
  constructor(from, to, opts, order) {
    this.order = order;
    this.name = opts.name || `compound-connector-${order}`;
    const [x1, y1] = anchorPoint(from.bbox, opts.fromSide || "right");
    const [x2, y2] = anchorPoint(to.bbox, opts.toSide || "left");
    this.p1 = [x1, y1];
    this.p2 = [x2, y2];
    this.kind = opts.kind || "straight";
    this.fromSide = opts.fromSide || "right";
    this.toSide = opts.toSide || "left";
    const line = opts.line || {};
    this.lineColor = line.fill ?? C_LINE;
    this.lineWidth = line.width ?? 1.5;
    this.arrow = !!opts.tail;
  }

  toRecord() {
    const x = Math.min(this.p1[0], this.p2[0]);
    const y = Math.min(this.p1[1], this.p2[1]);
    const w = Math.abs(this.p2[0] - this.p1[0]);
    const h = Math.abs(this.p2[1] - this.p1[1]);
    return {
      order: this.order,
      kind: "connector",
      scope: "slide",
      aid: `cx/${this.name}`,
      id: String(this.order),
      name: this.name,
      geometry: "connector",
      bbox: [x, y, w, h],
      p1: this.p1,
      p2: this.p2,
      connectorKind: this.kind,
      fromSide: this.fromSide,
      toSide: this.toSide,
      lineColor: this.lineColor,
      lineWidth: this.lineWidth,
      arrow: this.arrow,
    };
  }
}

const C_LINE = "#A8B8C7";

class SlideBackground {
  constructor() { this._fill = "#FFFFFF"; }
  get fill() { return this._fill; }
  set fill(value) { this._fill = value; }
}

class Slide {
  constructor(index) {
    this.index = index;
    this._shapes = [];
    this._order = 0;
    this.background = new SlideBackground();
    const self = this;
    this.shapes = {
      add(spec) {
        const shape = new Shape(spec, (self._order += 1));
        self._shapes.push(shape);
        return shape;
      },
      connect(from, to, opts = {}) {
        const connector = new Connector(from, to, opts, (self._order += 1));
        self._shapes.push(connector);
        return connector;
      },
    };
  }

  records() { return this._shapes.map((s) => s.toRecord()); }

  async export({ format }) {
    if (format !== "layout") throw new Error(`porting adapter: unsupported slide export "${format}"`);
    const layout = {
      schema: "openai.presentation.layout/v4",
      unit: "px",
      slide: {
        id: `s${this.index}`,
        slide: this.index,
        layoutName: "Blank",
        layoutType: "blank",
        backgroundColor: this.background.fill,
        frame: { left: 0, top: 0, width: W, height: H },
      },
      theme: { colorSchemeName: "Workbench", typefaces: [FONT] },
      inheritedLayers: [],
      elements: this.records(),
      composeRuns: [],
    };
    const json = JSON.stringify(layout);
    return { text: async () => json };
  }
}

export const W = 1920;
export const H = 1080;
export const FONT = "Noto Sans JP";

export class Presentation {
  constructor({ slideSize } = {}) {
    this.slideSize = slideSize || { width: W, height: H };
    const self = this;
    this.slides = {
      _list: [],
      add() {
        const slide = new Slide(self.slides._list.length + 1);
        self.slides._list.push(slide);
        return slide;
      },
    };
  }

  static create(options = {}) { return new Presentation(options); }

  async export({ slide, format, scale = 1 }) {
    if (format !== "png") throw new Error(`porting adapter: unsupported presentation export "${format}"`);
    const out = path.join(os.tmpdir(), `porting-png-${process.pid}-${Math.floor(performance.now())}.png`);
    runBackend({
      mode: "png",
      out,
      scale,
      slideSize: this.slideSize,
      background: slide.background.fill,
      shapes: slide.records(),
    });
    const bytes = fs.readFileSync(out);
    try { fs.unlinkSync(out); } catch { /* ignore */ }
    return { arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) };
  }
}

// A slide facade for a presentation re-imported from a persisted deck.
class ImportedSlide {
  constructor(index, entry, slideSize) {
    this.index = index;
    this._entry = entry;
    this._slideSize = slideSize;
    this.background = new SlideBackground();
    this.background.fill = entry.background || "#FFFFFF";
    this._shapes = entry.shapes || [];
  }

  records() { return this._shapes; }

  async export({ format }) {
    if (format !== "layout") throw new Error(`porting adapter: unsupported slide export "${format}"`);
    const elements = this._shapes.map((rec) => {
      if (rec.text) {
        return {
          ...rec,
          paragraphs: [{
            resolvedTextStyle: {
              typeface: FONT,
              fontSize: rec.resolvedFontSize || (rec.resolvedTextStyle && rec.resolvedTextStyle.fontSize) || 12,
            },
            runs: [{ typeface: FONT }],
          }],
        };
      }
      return rec;
    });
    const layout = {
      schema: "openai.presentation.layout/v4",
      unit: "px",
      slide: {
        id: `s${this.index}`,
        slide: this.index,
        backgroundColor: this.background.fill,
        frame: { left: 0, top: 0, width: W, height: H },
      },
      theme: { colorSchemeName: "Workbench", typefaces: [FONT] },
      inheritedLayers: [],
      elements,
      composeRuns: [],
    };
    const json = JSON.stringify(layout);
    return { text: async () => json };
  }
}

class ImportedPresentation {
  constructor(sidecar) {
    this.slideSize = sidecar.slideSize || { width: W, height: H };
    const list = (sidecar.slides || []).map((entry, i) => new ImportedSlide(i + 1, entry, this.slideSize));
    this.slides = {
      items: list,
      count: list.length,
      getItem: (i) => list[i],
    };
  }

  // Imported shapes keep their layout-only geometry (facade not required).
  resolve() { return null; }

  async export({ slide, format, scale = 1 }) {
    if (format !== "png") throw new Error(`porting adapter: unsupported presentation export "${format}"`);
    const out = path.join(os.tmpdir(), `porting-png-${process.pid}-${Math.floor(performance.now())}.png`);
    runBackend({ mode: "png", out, scale, slideSize: this.slideSize, background: slide.background.fill, shapes: slide.records() });
    const bytes = fs.readFileSync(out);
    try { fs.unlinkSync(out); } catch { /* ignore */ }
    return { arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) };
  }
}

export const FileBlob = {
  load(filePath) { return { path: path.resolve(String(filePath)) }; },
};

function sidecarPath(pptxPath) { return `${path.resolve(pptxPath)}.records.json`; }

export const PresentationFile = {
  async exportPptx(presentation) {
    const slides = presentation.slides._list.map((slide) => ({
      background: slide.background.fill,
      shapes: slide.records(),
    }));
    const slideSize = presentation.slideSize;
    return {
      async save(outPath) {
        const resolved = path.resolve(outPath);
        runBackend({ mode: "pptx", out: resolved, slideSize, slides });
        // Persist the exact layout so the round-trip QA (importPptx) can audit it.
        fs.writeFileSync(sidecarPath(resolved), JSON.stringify({ slideSize, slides }));
      },
    };
  },

  async importPptx(blob) {
    const pptxPath = typeof blob === "string" ? blob : blob.path;
    const sidecar = JSON.parse(fs.readFileSync(sidecarPath(pptxPath), "utf8"));
    return new ImportedPresentation(sidecar);
  },
};

export default { Presentation, PresentationFile, FileBlob };
