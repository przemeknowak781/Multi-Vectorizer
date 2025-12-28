Implementation Roadmap: Smart Pipeline & GUI
Phase 1: Backend Architecture (The "Processor" Class)
Refactor the code into a stateful class structure to handle the multi-stage pipeline.

[ ] Create IconProcessor class:

[ ] __init__: Load RealESRGAN model (lazy loading: only load on first request).

[ ] upscale_image(image, force=False): Implements the <1000px logic. Returns PIL.Image.

[ ] preview_filters(image, n_colors, sharpness,...): Accepts the upscaled image, returns a Raster Preview (processed PNG). This must be optimized for speed (<500ms).

[ ] trace_vector(image, settings): Accepts the processed image, runs VTracer, returns SVG string/path.

Phase 2: GUI Development (Gradio Blocks)
Build the reactive interface.

Layout Specification:
Header: Title & Description.

Row 1 (Input & Config):

Col A: gr.Image(label="Input", sources=['upload', 'clipboard'])

Col B:

gr.CheckboxGroup(, value=)

Tab "Preprocessing" (Live Preview Controls):

Colors: Slider (2-64, default 16). Active only if Posterize checked.

Sharpness: Slider (0-2.0, default 1.0).

Denoise: Slider (0-10, default 1).

Tab "Vectorization" (Engine Controls):

Corner Sensitivity: Slider (0-180, default 45).

Smoothing: Slider (1-10, default 4).

Mode: Radio.

Row 2 (Feedback Loop):

Col A: gr.Image(label="Raster Preview (What the AI sees)", interactive=False)

Note: This updates when sliders change.

Col B: gr.Image(label="Vector Result (SVG)", show_download_button=True)

Row 3 (Actions):

Big Button: GENERATE VECTOR (Triggers the final tracing step).

Phase 3: Wiring & Logic (The "Smart" Part)
[ ] Event: Image Upload

Trigger processor.upscale_image.

Store result in gr.State(variable="upscaled_cache").

Trigger preview_filters immediately to show the initial state.

[ ] Event: Preprocessing Slider Change

Crucial: Do NOT re-run upscaling.

Read from upscaled_cache.

Run processor.preview_filters.

Update Raster Preview component.

[ ] Event: "Generate Vector" Click

Read the current image from Raster Preview (or regenerate filters to be safe).

Run processor.trace_vector.

Update Vector Result.

Phase 4: Dependencies & Optimization
[ ] Install & Check:

Bash
pip install gradio opencv-python-headless scikit-learn numpy shapely vtracer
npm install -g svgo  # System dependency check
[ ] Performance Tuning:

Ensure MiniBatchKMeans is used for color reduction.

Ensure RealESRGAN runs on CUDA if available, else CPU (warn user about CPU latency).

QA Checklist
[ ] Does uploading a 128x128 icon trigger Upscale?

[ ] Does uploading a 2000x2000 scan SKIP Upscale?

[ ] Does moving the "Colors" slider update the Raster Preview almost instantly?

[ ] Does the final SVG have clean edges (no pixel stairs)?