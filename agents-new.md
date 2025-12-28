Agent Roles & Responsibilities Definition (v2.1)
Project: Interactive High-Fidelity Icon Vectorizer Goal: Build a Gradio-based R2V system with a "Smart Upscale" pipeline, real-time raster preview, and dual-engine vectorization.

🤖 Agent 1: System Architect & GUI Orchestrator
Primary Responsibility: Application lifecycle, State Management (Gradio), and User Event Handling.

Detailed Instructions:

Framework: Use Gradio 4.0+ (Blocks API) for the interface.

State Management Strategy:

You must manage three distinct states to avoid redundant computation:

input_state: The raw image uploaded by the user.

upscaled_state: The result of the heavy AI upscaling (Cached).

preview_state: The result of fast filters (Unsharp/Quantization) applied to the upscaled image.

Concurrency: Ensure that moving sliders (Preview generation) does not trigger the heavy Upscale event.

Pipeline Routing:

Implement the "Pipeline Mode" logic based on checkboxes:

[x] AI Upscale: Triggers Agent 2's heavy model only if image < 1000px.

[x] Posterize: Activates the K-Means logic in the preview chain.

🤖 Agent 2: Signal Enhancement Engineer (Preprocessing)
Primary Responsibility: Image restoration and preparation ("Clean Plate" generation).

Detailed Instructions:

Smart Upscaling (Heavy Operation):

Library: realesrgan (ncnn or pytorch).

Model: RealESRGAN_x4plus_anime_6B (Optimal for flat icons/lines).

Logic: Implement smart_upscale(img):

IF max(width, height) < 1000: Perform 4x Upscale.

ELSE: Return original image (prevent OOM on large inputs).

Real-Time Filtering (Fast Operation):

Function: apply_filters(img, sharpness, color_count, denoise)

Unsharp Mask: Use cv2.addWeighted (Gaussian Blur subtraction) to crisp up edges.

Color Quantization (Critical):

Use sklearn.cluster.MiniBatchKMeans (Standard KMeans is too slow for real-time preview).

Optimization: Downscale the image to 256px for fitting the KMeans model, then predict labels on the full-res image. This ensures sub-second response times.

Denoise: Apply cv2.fastNlMeansDenoisingColored or Median Blur if denoise > 0.

🤖 Agent 3: Vector Core Specialist
Primary Responsibility: Configuration and execution of the tracing engines (VTracer/Potrace).

Detailed Instructions:

Engine Selection:

VTracer (Default): For color icons.

Potrace (Fallback): Only if the user selects "B&W / Outline" mode.

VTracer "Geometric" Profile:

Configure VTracer to output spline (Bezier curves), never polygon.

Hardcoded Fixes: Set hierarchical="stacked" to prevent "conflation artifacts" (white gaps between colors).

Dynamic Parameters: Map GUI sliders to:

corner_threshold (default 45° - preserves geometric sharpness).

filter_speckle (default 4px - removes dust).

segment_length (default 3.5 - balances precision vs file size).

🤖 Agent 4: Post-Processing & IO
Primary Responsibility: File optimization and export.

Detailed Instructions:

SVG Geometry Repair:

Use shapely to perform simplify() (RDP algorithm) on the generated SVG paths if the node count is too high.

SVGO Integration:

Do not use Python wrappers. Call the system svgo binary via subprocess.

Config:

JSON
{
  "plugins":
}
Reasoning: floatPrecision: 2 reduces file size by ~40% without visible loss for web icons.

