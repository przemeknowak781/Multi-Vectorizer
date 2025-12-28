import gradio as gr
from PIL import Image
from core_logic import vectorizer_engine
import os
import shutil

def process(image, colors, speckle, corner, mode):
    if image is None:
        return None, ""
        
    # Save uploaded PIL image to temp path
    input_path = "temp_input.png"
    image.save(input_path)
    
    try:
        svg_path = vectorizer_engine(input_path, colors, speckle, corner, mode)
        
        # Read SVG for preview
        with open(svg_path, 'r', encoding='utf-8') as f:
            svg_content = f.read()
            
        # Create a responsive HTML container for the SVG
        # We explicitly set sizing on the svg container to ensure it fits nicely in the UI
        html_preview = f"""
        <div style="
            display: flex; 
            justify-content: center; 
            align-items: center; 
            background-color: #f3f4f6; 
            border: 2px dashed #d1d5db; 
            border-radius: 8px; 
            padding: 20px; 
            height: 500px; 
            overflow: hidden;">
            <div style="width: 100%; height: 100%; display: flex; justify-content: center; align-items: center;">
                {svg_content.replace('width=', 'data-width=').replace('height=', 'data-height=').replace('<svg', '<svg width="100%" height="100%" preserveAspectRatio="xMidYMid contain"')}
            </div>
        </div>
        """
        
        return svg_path, html_preview
        
    except Exception as e:
        print(f"Error: {e}")
        return None, f"Error: {e}"

# Locate sample image if available
sample_image = "purp.png"
examples = []
if os.path.exists(sample_image):
    examples = [[sample_image, 4, 16, 45, "spline"]]

with gr.Blocks(title="Pro Icon Vectorizer") as demo:
    gr.Markdown("# ⚡ Advanced Raster-to-Vector Converter")
    gr.Markdown("Calibrated for geometric logos (e.g. 'high-fidelity' icons).")
    
    with gr.Row():
        with gr.Column(scale=1):
            input_img = gr.Image(type="pil", label="Input Raster")
            
            with gr.Group():
                gr.Markdown("### Calibration Settings")
                s_colors = gr.Slider(2, 32, value=4, step=1, label="Color Count (Posterization)")
                s_speckle = gr.Slider(0, 100, value=16, step=1, label="Speckle Filter (Noise)")
                s_corner = gr.Slider(0, 90, value=45, step=1, label="Corner Sharpness")
                r_mode = gr.Radio(["spline", "polygon"], value="spline", label="Curve Mode")
            
            # Manual trigger still useful
            btn = gr.Button("Regenerate Vector", variant="primary")
        
        with gr.Column(scale=1):
            gr.Markdown("### Live Preview")
            html_preview = gr.HTML(label="SVG Preview")
            output_file = gr.File(label="Download SVG")
    
    if examples:
        gr.Examples(examples=examples, inputs=[input_img, s_colors, s_speckle, s_corner, r_mode])

    # --- Live Preview Bindings ---
    # Use .release() for sliders to wait until user stops dragging (performance)
    # Use .change() for radio and image
    
    inputs = [input_img, s_colors, s_speckle, s_corner, r_mode]
    outputs = [output_file, html_preview]
    
    s_colors.release(fn=process, inputs=inputs, outputs=outputs)
    s_speckle.release(fn=process, inputs=inputs, outputs=outputs)
    s_corner.release(fn=process, inputs=inputs, outputs=outputs)
    
    r_mode.change(fn=process, inputs=inputs, outputs=outputs)
    input_img.change(fn=process, inputs=inputs, outputs=outputs)
    
    btn.click(fn=process, inputs=inputs, outputs=outputs)

if __name__ == "__main__":
    demo.launch(inbrowser=True)
