Agent Roles & Responsibilities Definition
Project: Ultra-High Fidelity Icon Vectorizer Goal: Create a production-grade R2V (Raster-to-Vector) generator with quality exceeding standard solutions, utilizing a hybrid pipeline (Algorithmic + AI).

🤖 Agent 1: System Architect & Orchestrator
Primary Responsibility: Data flow management, error handling, and decision routing (Strategy Pattern).

Detailed Instructions:

Framework: Use Python 3.10+ with asyncio. The architecture must be modular (Clean Architecture).

Decision Logic (Router):

Implement input image analysis logic prior to vectorization.

If image has < 3 colors and high contrast -> route to Potrace Strategy.

If image is a "Flat/Material Design" icon -> route to VTracer Strategy.

If image contains typography or complex semantics (optional) -> route to StarVector Strategy.

Dependency Injection: Modules (Preprocessing, Engine, Postprocessing) must be injected to allow for easy swapping (e.g., replacing VTracer with a newer model in the future).

CLI/API: Prepare a CLI entry point accepting arguments: --input, --output, --fidelity (Low/High/Ultra), --mode (Icon/Logo/Illustration).

🤖 Agent 2: Signal Processing Engineer (Preprocessing)
Primary Responsibility: Preparing the perfect raster image ("Clean Plate") for the vectorization engine.

Detailed Instructions:

Super-Resolution (Upscaling):

Implement Real-ESRGAN support (model RealESRGAN_x4plus).

Logic: If input image is < 512px, perform upscale x4.

Force discriminator mode to ensure edges are sharp ("hard cut") rather than blurry.

Color Quantization (Key Element):

Do not use RGB space for quantization.

Workflow: Convert RGB -> CIELAB -> MiniBatchKMeans (scikit-learn) -> Return to RGB.

Implement "Elbow Method" or a hard limit (e.g., 16-32 colors for icons) to reduce the number of paths.

Denoising:

Apply a gentle median filter (kernel 3x3) before upscaling to remove JPEG noise.

🤖 Agent 3: Vector Engine Specialist (Core)
Primary Responsibility: Configuration and execution of R2V engines.

Detailed Instructions:

VTracer Implementation (Primary):

Use Python bindings (vtracer).

Critical Configuration for Icons (Hardcoded presets):

hierarchical: 'stacked' (prevents white gaps between shapes).

corner_threshold: 45 (to preserve geometric sharpness).

mode: 'spline' (Bézier curves).

filter_speckle: 4 (speckle removal).

segment_length: 3.5 (high precision).

StarVector Implementation (Secondary/High-End):

Implement support for the StarVector-8B model in quantized version (GGUF) via llama.cpp-python or transformers (if GPU allows).

Treat this as the "Premium Path" for logos.

Potrace Implementation (Fallback):

For binary images, use pypotrace for maximum speed and minimal file size.

🤖 Agent 4: Geometry Mathematician (Post-processing)
Primary Responsibility: SVG topology repair, boolean operations, and file optimization.

Detailed Instructions:

Topological Repair:

Use the Skia library (skia-python) for Boolean Operations.

If VTracer generated "stacked" layers, implement a flatten_layers() function that performs a Difference operation on lower layers relative to upper ones (to achieve a "flat" file for plotters/CNC).

Simplification:

Implement the Ramer-Douglas-Peucker (RDP) algorithm (e.g., using rdp or shapely).

Set epsilon in the range 0.5 - 1.0 px to remove micro-jitter in lines without altering the icon's shape.

Final Optimization (SVGO):

Do not use outdated Python wrappers. Use subprocess to call the svgo binary (Node.js).

Required SVGO Config:

JavaScript
{
  plugins:
}
