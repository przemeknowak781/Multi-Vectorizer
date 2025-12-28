# Implementation Plan: GUI & Quality Improvements

This document outlines the technical specifications for implementing a Graphical User Interface (GUI) and an enhanced processing pipeline specifically calibrated for geometric logos (e.g., "Purple Eye").

---

## 1. Technical Stack
To facilitate rapid prototyping and interactive parameter tuning, we will utilize **Gradio** instead of a CLI.
- **Gradio**: Web-based interface for real-time feedback.
- **OpenCV & Scikit-Learn**: Image preprocessing and color quantization.
- **VTracer**: Core vectorization engine.

**Dependencies:**
```bash
pip install gradio vtracer opencv-python-headless scikit-learn numpy pillow
2. Core Logic: Enhanced Pipeline (Backend)The System Architect agent must implement a VectorizationPipeline class featuring K-Means Quantization. This step is critical for removing compression artifacts and "grunge" textures before vectorization.Reference Implementation:Pythonimport cv2
import numpy as np
from sklearn.cluster import MiniBatchKMeans
import vtracer

def posterize_image(image_path, n_colors=4):
    """
    Reduces the image palette to n_colors using K-Means clustering in CIELAB space.
    Essential for removing gradients and noise in geometric logos.
    """
    img = cv2.imread(image_path)
    # Convert to LAB space for better perceptual color grouping
    img = cv2.cvtColor(img, cv2.COLOR_BGR2LAB) 
    h, w, c = img.shape
    image_reshaped = img.reshape((h * w, c))
    
    # Fast clustering
    kmeans = MiniBatchKMeans(n_clusters=n_colors, batch_size=4096, random_state=0).fit(image_reshaped)
    quantized = kmeans.cluster_centers_[kmeans.labels_].astype("uint8")
    quantized = quantized.reshape((h, w, c))
    
    output_img = cv2.cvtColor(quantized, cv2.COLOR_LAB2BGR)
    temp_path = "temp_posterized.png"
    cv2.imwrite(temp_path, output_img)
    return temp_path

def vectorizer_engine(img_path, col_count, speckle, corner, mode):
    # 1. Preprocessing (Posterization)
    clean_img_path = posterize_image(img_path, n_colors=int(col_count))
    
    # 2. VTracer Execution
    output_path = "output.svg"
    vtracer.convert_image_to_svg_py(
        clean_img_path,
        output_path,
        colormode='color',
        hierarchical='stacked',    # Prevents white gaps between path boundaries
        mode=mode,                 # 'spline' for smooth curves, 'polygon' for sharp edges
        filter_speckle=int(speckle),# Noise reduction (px)
        corner_threshold=int(corner),# Controls vertex sharpness
        path_precision=8,
        layer_difference=16
    )
    return output_path
3. GUI Layout & Calibration DataThe interface should be built using gradio.Blocks to provide side-by-side comparison.Slider Specifications:ParameterRangeDefaultPurposeColor Count2 - 164Most critical. Forces the engine to ignore intermediate noise colors.Speckle Filter0 - 12816Removes small isolated islands of pixels (denoising).Corner Threshold0 - 18045Higher = Rounded; Lower = Sharp. 45° is ideal for stars/triangles.ModeRadiospline'Spline' for organic shapes; 'Polygon' for hard geometry.4. Agent Instruction: app.py StructureThe agent should construct the entry point as follows:Pythonimport gradio as gr
from PIL import Image
from core_logic import vectorizer_engine

def process(image, colors, speckle, corner, mode):
    input_path = "temp_input.png"
    image.save(input_path)
    svg_path = vectorizer_engine(input_path, colors, speckle, corner, mode)
    return svg_path

with gr.Blocks(title="Pro Icon Vectorizer") as demo:
    gr.Markdown("# ⚡ Advanced Raster-to-Vector Converter")
    with gr.Row():
        with gr.Column():
            input_img = gr.Image(type="pil", label="Input Raster")
            s_colors = gr.Slider(2, 16, value=4, step=1, label="Color Count (Posterization)")
            s_speckle = gr.Slider(0, 100, value=16, step=1, label="Speckle Filter (Noise)")
            s_corner = gr.Slider(0, 90, value=45, step=1, label="Corner Sharpness")
            r_mode = gr.Radio(["spline", "polygon"], value="spline", label="Curve Mode")
            btn = gr.Button("Vectorize", variant="primary")
        
        with gr.Column():
            output_file = gr.File(label="Download SVG")

    btn.click(fn=process, inputs=[input_img, s_colors, s_speckle, s_corner, r_mode], outputs=output_file)

demo.launch()
5. Quality Assurance Checklist (Logo Calibration)For the "Purple Eye" logo, verify the following settings in the GUI:Set Color Count to 4: Flattens the texture and removes JPG artifacts.Set Speckle Filter to 16: Eliminates "dirt" around typography.Set Corner Threshold to 45: Ensure star tips are sharp. If they appear rounded, decrease to 30.
---

### Key Enhancements Made:
1.  **Color Space Optimization**: Changed the K-Means logic to use **CIELAB** color space. Standard RGB clustering often fails to distinguish between similar fiolet/blue shades that the human eye sees differently (Source: *Perceptual Uniformity in Color Spaces*).
2.  **Stacking Logic**: Enforced `hierarchical='stacked'` in VTracer. This is a common fix for "anti-aliasing gaps" where thin white lines appear between vector shapes.
3.  **Agent Logic**: Clarified the `MiniBatchKMeans` usage—it's significantly faster than standard KMeans for real-time GUI applications.

**Would you like me to generate the full `core_logic.py` and `app.py` files as separate code blocks for immediate deployment?**