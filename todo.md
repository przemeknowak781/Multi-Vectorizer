Implementation Roadmap: High-Fidelity Icon Vectorizer
Phase 1: Initialization and Environment
[x] Setup Project: Initialize repository, configure poetry or uv (dependency management).

[ ] Dependencies: Install key libraries:

[x] numpy, opencv-python-headless, scikit-learn (Processing)

[x] torch, realesrgan (AI Upscaling)

[x] vtracer, pypotrace (Vector Engines)

[x] skia-python, shapely (Geometry)

[x] External Tools: Check for node availability and install svgo (npm install -g svgo).

Phase 2: Preprocessing Module (Signal Restoration)
[x] Image Loader: Create a class for loading and converting images (handle Alpha channel - transparency).

[x] Upscaler: Implement a wrapper for Real-ESRGAN. Add model caching to avoid reloading on every call.

[x] Color Quantizer: Implement K-Means function in Lab space.

[x] Task: Write a function that automatically selects k (number of colors) using the "Elbow Method" if the user does not provide a parameter.

Phase 3: Vectorization Engines (Core Engines)
[x] VTracer Wrapper: Implement function calling VTracer with "Geometric High-Fidelity" parameters (defined in agents.md).

[x] Potrace Wrapper: Implement path for black and white images.

[ ] (Optional) StarVector: Prepare inference script for the GGUF model (hardware permitting).

Phase 4: Post-processing and Geometry
[x] SVG Parser: Implement loading of raw SVG (VTracer output) into geometric objects.

[x] Simplification: Apply RDP algorithm to SVG paths.

[x] Flattening (Boolean Ops): Implement function using skia-python to "cut out" overlapping layers (avoid overdraw).

Phase 5: Final Optimization
[x] SVGO Bridge: Write a Python function optimize_svg(content: str) -> str that pipes the stream to the svgo process with the appropriate config file.

[x] Precision Rounding: Ensure all coordinates in the final SVG have max. 2 decimal places.

Phase 6: CLI and Integration
[x] Main Loop: Connect all modules in main.py.

[x] CLI: Handle arguments (argparse / typer).

[x] Tests: Prepare a test suite with 5 difficult icons (gradients, low resolution, geometric shapes) and compare results.

Hardcoded Parameters (Best Practices)
Parameter	Value	Where?
upscale_factor	4	Real-ESRGAN
vtracer.corner_threshold	45	VTracer Config
vtracer.mode	'spline'	VTracer Config
rdp.epsilon	0.5	Post-processing
svgo.floatPrecision	2	SVGO Config
