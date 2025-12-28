content = """# agents.md — Automated “Small Reference Image → Crisp SVG Icon” Pipeline (2025/2026)

This document is a **hands-on implementation spec** for an automated pipeline that takes **small reference images** (PNG/JPG, often with anti-aliasing or limited pixels) and produces **high-fidelity, smooth, production-ready SVG icons** that closely match the reference (contours, corners, and fills).

It is written so that coding agents can implement it **end-to-end without guessing**.

---

## 0) What “success” means (measurable)

Your pipeline must optimize for:

1. **Fidelity**: SVG rasterized back to PNG matches the reference (after normalization) across multiple target sizes (e.g., 16/24/32/64/256).
2. **Crisp edges**: smooth contours, no jagged aliasing, no “double edges”.
3. **Clean geometry**: constrained number of paths/nodes; avoid thousands of tiny shapes unless unavoidable.
4. **No seams between adjacent shapes**: avoid background showing through between touching fills.
5. **Deterministic + scalable**: batch processing, retries, QA gating, reproducible results.

---

## 1) Tooling choices (recommended defaults)

### Backends (vectorization engines)

Use **three backends** and route automatically:

- **BW backend (monochrome icons): Potrace (via ts-potrace in Node/TS)**
  - Great for clean contours from binarized images.
  - Tunable “corner vs smooth” using `alphaMax` / `optTolerance` / `turdSize`.
  - Docs: Potrace man page + parameter meanings and ranges.  
    - `alphamax` controls corner detection; `0` = polygon, `>4/3` suppresses corners → very smooth.  
      https://potrace.sourceforge.net/potrace.1.html  
    - Optimization (`opticurve`, `opttolerance`) described in Potrace library docs.  
      https://potrace.sourceforge.net/potracelib.pdf  
  - Node/TS: `ts-potrace` exposes these parameters directly (usage examples + options).  
    https://ts-potrace.netlify.app/features/bitmap-tracing

- **Color/flat backend (most icon packs): VTracer (CLI or library)**
  - Handles color images (unlike Potrace’s B/W requirement).
  - Important CLI options: `--mode spline|polygon|pixel`, `--corner_threshold`, `--filter_speckle`, `--gradient_step`, `--color_precision`, `--preset bw|poster|photo`, etc.  
    https://github.com/visioncortex/vtracer

- **High-fidelity fallback (hard cases, anti-alias, tiny inputs): Vectorizer.AI API**
  - Production-grade tracing API: `POST https://vectorizer.ai/api/v1/vectorize` (multipart) returns SVG by default.
  - Supports preview/test modes, retention tokens, multi-format download, rate limiting guidance, and many output options.  
    https://vectorizer.ai/api  
  - Output options include seam prevention (“Gap Filler”) and non-scaling strokes (with Illustrator caveats).  
    https://vectorizer.ai/api/outputOptions  
  - Error codes (retry logic):  
    https://vectorizer.ai/api/errors

> Why not diffusion “icon generation” here?  
> Because your requirement is **faithful contour reproduction** of the reference. Deterministic vectorization + controlled smoothing wins for this problem.

---

## 2) System architecture (agents & responsibilities)

Implement as a job-based pipeline:

[Ingest] → [Preprocess] → [Router] → [Vectorize Backend] → [Postprocess SVG] → [QA Gate] → [Export]
↘ (Retry/Tune loop) ↗

markdown
Zawsze pokazuj szczegóły

Skopiuj kod

### Agents

1. **IngestAgent**
   - Reads input image(s), assigns job IDs, stores originals.
2. **PreprocessAgent**
   - Normalizes background/alpha, upscales, denoises, optionally quantizes colors.
   - Produces canonical `preprocessed.png`.
3. **RouterAgent**
   - Classifies image: BW vs flat-color vs photo/anti-aliased.
   - Chooses backend order (e.g., Potrace → VTracer → Vectorizer fallback).
4. **VectorizeAgent**
   - Executes chosen backend (ts-potrace / vtracer / Vectorizer API).
   - Supports parameter sweeps (multiple candidates per image).
5. **PostprocessAgent**
   - Normalizes SVG: viewBox, size, remove junk, optional SVGO.
6. **QualityGateAgent**
   - Rasterizes SVG, compares to reference at multiple sizes, enforces complexity limits.
7. **RetryTuneAgent**
   - If QA fails: adjust parameters (preprocess + backend params) and retry deterministically.
8. **ExportAgent**
   - Writes final SVG + metadata JSON (scores, params used, warnings).

---

## 3) Repo layout (TypeScript-first)

icon-pipeline/
package.json
tsconfig.json
src/
cli.ts
config/
defaults.ts
schema.ts
agents/
ingest.ts
preprocess.ts
router.ts
vectorize/
potrace.ts
vtracer.ts
vectorizerAi.ts
postprocess.ts
qa.ts
retryTune.ts
export.ts
lib/
imageStats.ts
rasterizeSvg.ts
similarity.ts
complexity.ts
logging.ts
assets/
golden/ # test fixtures
docker/
vtracer.Dockerfile

markdown
Zawsze pokazuj szczegóły

Skopiuj kod

---

## 4) Dependency stack (Node 20+)

Recommended packages:

- `sharp` (image IO + resize + compositing)
- `ts-potrace` (Potrace wrapper)  
- `execa` (run `vtracer` binary deterministically)
- `svgo` (SVG optimization; keep conservative config)
- `@resvg/resvg-js` (rasterize SVG for QA; fast + deterministic)
- `pixelmatch` (diff)
- `p-limit` (bounded concurrency)
- `undici` or `axios` + `form-data` (Vectorizer.AI API POST)

---

## 5) PreprocessAgent (the most important stage)

### 5.1 Normalize alpha + background

Goal: avoid ambiguous edges.

Rules:
- If input has transparency: **keep alpha** but composite onto a known background for BW decisions (e.g., white) and store both:
  - `pre_alpha.png` (preserve alpha)
  - `pre_flat_white.png` (alpha composited on white)
- If no transparency: treat as opaque.

### 5.2 Upscale small inputs (critical)

For tiny references (e.g., 16–128 px):
- Upscale to a canonical working size, e.g. `512×512` or `1024×1024`.
- Choose resampler:
  - If “pixel art” (few colors, hard edges): **nearest**.
  - Otherwise: **Lanczos** (sharp but not blocky).

Implement heuristic:
- Compute unique colors after a quick quantization; if ≤ ~32 colors and edges are axis-aligned often → treat as pixel-ish.

### 5.3 Denoise / despeckle

- Use mild denoise (median / small blur) only if input has compression noise.
- Avoid blurring edges too much; better to denoise before upscaling, then sharpen lightly.

### 5.4 Optional color quantization (for icon-style)

For flat-color icons:
- Reduce palette to N colors (e.g., 2–12).
- Why: vectorizers behave better with clean regions than with anti-alias gradients.

Vectorizer.AI can do this via `processing.max_colors` and/or `processing.palette` (snap/remap colors).  
https://vectorizer.ai/api  (see `processing.max_colors` and `processing.palette`)

---

## 6) RouterAgent (backend selection logic)

Input: `preprocessed.png` + stats

Compute:
- `hasAlpha`
- `colorCountApprox` (after quick quantization)
- `gradientLikelihood` (e.g., many near-neighbor colors)
- `edgeSoftness` (anti-alias measure)

Routing rules (default):

1. **BW/Pure outline** if:
   - `colorCountApprox <= 2` OR image can be binarized cleanly
   → use **Potrace** first.

2. **Flat-color icon** if:
   - `2 < colorCountApprox <= 24` and gradientLikelihood low
   → use **VTracer** first (mode spline, preset poster).

3. **Hard case** if:
   - tiny input + heavy anti-alias OR gradients OR many colors
   → try **Vectorizer.AI** early or as fallback.

---

## 7) VectorizeAgent implementations

### 7.1 Potrace backend (ts-potrace)

Use `ts-potrace` trace with explicit parameters:

- `threshold`: fixed 0–255 OR auto
- `turdSize`: speckle suppression
- `alphaMax`: corner threshold (smoothness)
- `optCurve`: true
- `optTolerance`: curve simplification tolerance

Potrace parameter behavior:
- `alphamax`:
  - `0` => polygon (no smoothing)
  - `1` default
  - `>4/3` => suppress corners (very smooth)  
  https://potrace.sourceforge.net/potrace.1.html  
- Curve optimization:
  - `opticurve` toggles simplification; `opttolerance` controls how aggressive.  
  https://potrace.sourceforge.net/potracelib.pdf  
- `turdsize` removes small isolated regions (“despeckle”).  
  https://pythonhosted.org/pypotrace/ref.html  
- ts-potrace usage examples & options:  
  https://ts-potrace.netlify.app/features/bitmap-tracing

**Default candidate sweep (BW):**
- thresholds: `[auto, 110, 128, 145]`
- alphaMax: `[0.6, 1.0, 1.333]`
- turdSize: `[2, 5]`
- optTolerance: `[0.2, 0.4]`

Generate candidates, QA-score them, pick best.

### 7.2 VTracer backend (CLI)

Install:
- `cargo install vtracer` (or use releases).  
  https://github.com/visioncortex/vtracer

Core CLI signature:
`vtracer [OPTIONS] --input <input> --output <output>`  
Key options (from README):
- `--colormode color|bw`
- `--mode pixel|polygon|spline`
- `--color_precision`
- `--corner_threshold`
- `--filter_speckle`
- `--gradient_step`
- `--hierarchical stacked|cutout`
- `--path_precision`
- `--preset bw|poster|photo`
- `--segment_length`
- `--splice_threshold`  
https://github.com/visioncortex/vtracer

**Default candidate sweep (flat color icons):**
- `--mode spline`
- `--preset poster` (icons) OR `photo` (complex)
- `--color_precision`: `[6, 7, 8]`
- `--corner_threshold`: `[20, 30, 45]`
- `--filter_speckle`: `[2, 4, 8]`
- `--gradient_step`: `[8, 12, 16]`
- `--path_precision`: `[3, 4]`
- `--hierarchical stacked` (default)

### 7.3 Vectorizer.AI backend (API)

Endpoint:
- `POST https://vectorizer.ai/api/v1/vectorize` (multipart form)
Quickstart example is in their docs.  
https://vectorizer.ai/api

Useful parameters for icon pipelines:
- `mode`: `test`, `test_preview`, `production`, `preview`  
- `input.max_pixels`: shrink/limit processing
- `processing.max_colors`: palette reduction (important for icons)
- `processing.palette`: snap/remap colors (power tool for cleanup)
- `processing.shapes.min_area_px`: discard tiny junk shapes
- `output.file_format=svg`
- `output.svg.adobe_compatibility_mode=true` if you must open in Illustrator (disables unsupported features)  
https://vectorizer.ai/api

Seam prevention:
- Their “Gap Filler” is designed to prevent background showing through between adjacent shapes.  
  https://vectorizer.ai/api/outputOptions

Retries & scaling:
- They document linear backoff on `429 Too Many Requests` and recommend starting batch jobs around ~5 threads.  
  https://vectorizer.ai/api
- Error codes list includes overload/timeouts (e.g., `503` codes).  
  https://vectorizer.ai/api/errors

---

## 8) PostprocessAgent (SVG normalization)

Minimum steps:
1. Ensure `viewBox` exists and matches bounds.
2. Remove hard-coded width/height unless you want fixed sizing.
3. Normalize to:
   - `fill-rule`, `stroke-linecap`, `stroke-linejoin` (if using strokes).
4. Run **SVGO in conservative mode**:
   - Do NOT collapse transforms that may shift pixel alignment unexpectedly.
   - Keep decimals moderate (e.g., 3–4).

---

## 9) QualityGateAgent (accept/reject + pick best candidate)

### 9.1 Raster-based similarity (primary)

Process:
1. Rasterize SVG to PNG at sizes: `[16, 24, 32, 64, 256]`.
2. Rasterize the **preprocessed reference** to the same sizes.
3. Compute similarity:
   - pixel diff (pixelmatch)
   - optional: edge-map diff (Sobel) → penalize contour mismatch

Score example:
- `score = 0.7 * (1 - meanPixelDiff) + 0.3 * (1 - edgeDiff)`

### 9.2 Complexity limits (secondary)

Reject candidates that violate:
- total number of `<path>` exceeds limit (e.g., 200 for icons)
- total path command count exceeds limit
- file size > X KB (e.g., 50–150 KB depending on pack)

### 9.3 Seam / gap check (optional)

Render at 400% zoom equivalent (e.g., 1024 px) on background:
- If you detect thin background seams between adjacent fills, either:
  - prefer Vectorizer.AI with gap filler
  - or slightly dilate shapes in post (harder; avoid unless necessary)

Vectorizer.AI explicitly documents a “Gap Filler” for this problem.  
https://vectorizer.ai/api/outputOptions

---

## 10) RetryTuneAgent (deterministic rescue strategies)

If QA fails, apply this fixed sequence:

1. **Preprocess tweaks**
   - Increase upscale (e.g., 512 → 1024)
   - Slightly adjust quantization (reduce palette)
   - Try alternate background composite (white vs black) for BW thresholding

2. **Backend parameter widening**
   - Potrace: widen `threshold` range, increase `turdSize`, increase `alphaMax`
   - VTracer: increase `filter_speckle`, raise `gradient_step`, switch `preset poster ↔ photo`
   - Vectorizer.AI: set `processing.max_colors` lower; raise `processing.shapes.min_area_px`

3. **Backend fallback order**
   - If Potrace/VTracer fail: Vectorizer.AI.

Stop after N attempts (e.g., 12 candidates) and label as `manual_review`.

---

## 11) Concrete implementation steps (do this in order)

### Step A — Bootstrap project
1. Create Node/TS repo.
2. Add dependencies listed in section 4.
3. Add `docker/vtracer.Dockerfile` (optional; best for reproducibility).

### Step B — Implement primitives
- `lib/imageStats.ts`: alpha, approx color count, gradient likelihood
- `lib/rasterizeSvg.ts`: resvg-js rasterizer wrapper
- `lib/similarity.ts`: pixelmatch + edge diff
- `lib/complexity.ts`: count paths, parse `d` commands

### Step C — Implement agents
- `agents/preprocess.ts`: output normalized PNGs
- `agents/router.ts`: choose route + sweeps
- `agents/vectorize/potrace.ts`: trace + candidates
- `agents/vectorize/vtracer.ts`: execa run + candidates
- `agents/vectorize/vectorizerAi.ts`: API POST + candidates + retry/backoff
- `agents/postprocess.ts`: svgo + normalization
- `agents/qa.ts`: score + accept/reject
- `agents/retryTune.ts`: deterministic retry plan
- `agents/export.ts`: write outputs and metadata

### Step D — CLI
`src/cli.ts` supports:
- `icon-pipe run --in ./inputs --out ./outputs --config ./config.json`
- `icon-pipe one --in a.png --out a.svg --debug`

---

## 12) Reference code snippets (minimal)

### 12.1 VTracer invocation (execa)
```ts
import { execa } from "execa";

export async function runVTracer(inputPng: string, outputSvg: string, args: {
  mode?: "spline"|"polygon"|"pixel";
  preset?: "poster"|"photo"|"bw";
  color_precision?: number;
  corner_threshold?: number;
  filter_speckle?: number;
  gradient_step?: number;
  path_precision?: number;
  hierarchical?: "stacked"|"cutout";
  segment_length?: number;
  splice_threshold?: number;
}) {
  const cliArgs: string[] = [
    "--input", inputPng,
    "--output", outputSvg,
    "--mode", args.mode ?? "spline",
  ];

  if (args.preset) cliArgs.push("--preset", args.preset);
  if (args.color_precision != null) cliArgs.push("--color_precision", String(args.color_precision));
  if (args.corner_threshold != null) cliArgs.push("--corner_threshold", String(args.corner_threshold));
  if (args.filter_speckle != null) cliArgs.push("--filter_speckle", String(args.filter_speckle));
  if (args.gradient_step != null) cliArgs.push("--gradient_step", String(args.gradient_step));
  if (args.path_precision != null) cliArgs.push("--path_precision", String(args.path_precision));
  if (args.hierarchical) cliArgs.push("--hierarchical", args.hierarchical);
  if (args.segment_length != null) cliArgs.push("--segment_length", String(args.segment_length));
  if (args.splice_threshold != null) cliArgs.push("--splice_threshold", String(args.splice_threshold));

  await execa("vtracer", cliArgs, { stdio: "inherit" });
}
12.2 Potrace (ts-potrace) candidate generation
ts
Zawsze pokazuj szczegóły

Skopiuj kod
import fs from "node:fs";
import { trace, Potrace } from "ts-potrace";

export function traceBwToSvg(inputPng: string, opts: {
  threshold?: number | "auto";
  turdSize?: number;
  alphaMax?: number;
  optCurve?: boolean;
  optTolerance?: number;
}): Promise<string> {
  const options: any = {
    threshold: opts.threshold === "auto" ? Potrace.THRESHOLD_AUTO : opts.threshold,
    turdSize: opts.turdSize ?? 2,
    alphaMax: opts.alphaMax ?? 1,
    optCurve: opts.optCurve ?? true,
    optTolerance: opts.optTolerance ?? 0.2,
  };

  return new Promise((resolve, reject) => {
    trace(inputPng, options, (err, svg) => {
      if (err) reject(err);
      else resolve(svg);
    });
  });
}
12.3 Vectorizer.AI API (undici) with backoff
ts
Zawsze pokazuj szczegóły

Skopiuj kod
import { request } from "undici";
import FormData from "form-data";
import fs from "node:fs";

function sleep(ms: number) { return new Promise(r => setTimeout(r, ms)); }

export async function vectorizeViaVectorizerAI(params: {
  apiId: string;
  apiSecret: string;
  inputPath: string;
  mode?: "test"|"test_preview"|"production"|"preview";
  processingMaxColors?: number;
  shapesMinAreaPx?: number;
  adobeCompat?: boolean;
}) {
  const form = new FormData();
  form.append("image", fs.createReadStream(params.inputPath));
  form.append("mode", params.mode ?? "test");
  if (params.processingMaxColors != null) form.append("processing.max_colors", String(params.processingMaxColors));
  if (params.shapesMinAreaPx != null) form.append("processing.shapes.min_area_px", String(params.shapesMinAreaPx));
  if (params.adobeCompat != null) form.append("output.svg.adobe_compatibility_mode", String(params.adobeCompat));

  // 180s idle timeout is recommended by Vectorizer.AI for transient load spikes.
  // https://vectorizer.ai/api
  const url = "https://vectorizer.ai/api/v1/vectorize";
  const auth = Buffer.from(`${params.apiId}:${params.apiSecret}`).toString("base64");

  let consecutive429 = 0;
  for (let attempt = 0; attempt < 5; attempt++) {
    const res = await request(url, {
      method: "POST",
      headers: {
        ...form.getHeaders(),
        Authorization: `Basic ${auth}`,
      },
      body: form as any,
      headersTimeout: 180_000,
      bodyTimeout: 180_000,
    });

    if (res.statusCode === 200) {
      const svg = await res.body.text();
      return svg;
    }

    if (res.statusCode === 429) {
      consecutive429++;
      await sleep(consecutive429 * 5000); // linear backoff (5s,10s,15s…)
      continue;
    }

    const msg = await res.body.text();
    throw new Error(`Vectorizer.AI failed: ${res.statusCode}: ${msg}`);
  }

  throw new Error("Vectorizer.AI failed after retries");
}
13) Operational config (example)
Create config.json:

json
Zawsze pokazuj szczegóły

Skopiuj kod
{
  "workSize": 1024,
  "targets": [16, 24, 32, 64, 256],
  "limits": { "maxPaths": 200, "maxFileKB": 120 },
  "bw": {
    "thresholds": ["auto", 110, 128, 145],
    "alphaMax": [0.6, 1.0, 1.333],
    "turdSize": [2, 5],
    "optTolerance": [0.2, 0.4]
  },
  "vtracer": {
    "presets": ["poster", "photo"],
    "mode": "spline",
    "colorPrecision": [6, 7, 8],
    "cornerThreshold": [20, 30, 45],
    "filterSpeckle": [2, 4, 8],
    "gradientStep": [8, 12, 16],
    "pathPrecision": [3, 4]
  },
  "vectorizerAi": {
    "mode": "test",
    "processingMaxColors": [0, 12, 8, 4],
    "shapesMinAreaPx": [0.125, 0.25, 0.5],
    "adobeCompat": false
  }
}
14) Notes on Adobe Illustrator compatibility
Vectorizer.AI documents that “non-scaling strokes” are widely supported in SVG viewers/editors except Adobe Illustrator, where this styling is ignored and strokes scale with zoom; they also provide an Adobe compatibility mode toggle.

Output options (non-scaling strokes + caveats): https://vectorizer.ai/api/outputOptions

API param: output.svg.adobe_compatibility_mode in the Vectorize endpoint: https://vectorizer.ai/api

If your customers open icons in Illustrator a lot:

set output.svg.adobe_compatibility_mode=true for Vectorizer.AI runs (when using that backend)

avoid relying on non-scaling strokes in final assets (or convert strokes to outlines).

15) Acceptance checklist (per icon)
An icon is DONE if:

QA score ≥ threshold (your chosen cutoff)

Passes complexity limits

Looks correct at 16/24/32 px (visual spot-check on a small sample set)

No seams between touching shapes (if applicable)

16) Minimal “MVP” build plan (fastest to ship)
Implement preprocess + router + Potrace + VTracer + QA.

Add Vectorizer.AI fallback only after you confirm what kinds of inputs fail locally.

Add parameter sweeps + retry tuning.

Add caching (hash input+config → output) to avoid reprocessing.

17) Source index (primary docs)
Vectorizer.AI API: https://vectorizer.ai/api

Vectorizer.AI Output Options (Gap Filler, non-scaling strokes): https://vectorizer.ai/api/outputOptions

Vectorizer.AI Errors: https://vectorizer.ai/api/errors

VTracer: https://github.com/visioncortex/vtracer

Potrace man page: https://potrace.sourceforge.net/potrace.1.html

Potrace library PDF: https://potrace.sourceforge.net/potracelib.pdf

ts-potrace bitmap tracing docs: https://ts-potrace.netlify.app/features/bitmap-tracing
"""
path = "/mnt/data/agents.md"
with open(path, "w", encoding="utf-8") as f:
f.write(content)
path

