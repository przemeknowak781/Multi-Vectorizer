import gradio as gr
from PIL import Image
from icongenerator.core_processor import IconProcessor
from icongenerator.ai_engine import AIEngine
import os
import time
import numpy as np
import cv2
import tempfile

# Initialize Processors (Lazy)
processor = IconProcessor()
ai_engine = AIEngine()

# Lazy-load stock pipeline to avoid import errors on startup
_stock_pipeline = None

def get_stock_pipeline():
    global _stock_pipeline
    if _stock_pipeline is None:
        from icongenerator.pipeline.stock_pipeline import StockQualityPipeline
        _stock_pipeline = StockQualityPipeline(
            output_dir="output_stock",
            mode="stock",
            min_quality_score=0.70
        )
    return _stock_pipeline

# --- Standard Pipeline Handlers ---

def on_upload(image, do_upscale):
    if image is None:
        return None, None
    if do_upscale:
        upscaled = processor.upscale_image(image)
    else:
        upscaled = image
    initial_preview = processor.preview_filters(upscaled, n_colors=16, sharpness=1.0, denoise=1)
    return upscaled, initial_preview

def on_filter_change(upscaled_image, do_posterize, n_colors, sharpness, denoise):
    if upscaled_image is None:
        return None
    effective_colors = int(n_colors) if do_posterize else 256
    preview = processor.preview_filters(
        upscaled_image, 
        n_colors=effective_colors, 
        sharpness=sharpness, 
        denoise=denoise
    )
    return preview

def on_generate_click(preview_image, corner, speckle, mode):
    if preview_image is None:
        return None, None
        
    # Use UUIDs for unique JS binding
    import uuid
    unique_id = str(uuid.uuid4())[:8]
    container_id = f"pan-zoom-{unique_id}"
    content_id = f"svg-content-{unique_id}"

    svg_path = processor.trace_vector(
        preview_image, 
        corner=corner, 
        speckle=speckle, 
        mode=mode
    )
    
    if svg_path and os.path.exists(svg_path):
        with open(svg_path, 'r', encoding='utf-8') as f:
            svg_content = f.read()
            
        html_preview = f"""
        <style>
            #{container_id} {{
                width: 100%;
                height: 500px;
                background-color: #f3f4f6;
                border: 2px dashed #d1d5db;
                border-radius: 8px;
                overflow: hidden;
                position: relative;
                cursor: grab;
            }}
            #{container_id}:active {{
                cursor: grabbing;
            }}
            #{content_id} {{
                width: 100%;
                height: 100%;
                transform-origin: 0 0;
                transition: transform 0.05s ease-out;
                display: flex;
                justify-content: center;
                align-items: center;
            }}
        </style>
        
        <div class="svg-wrapper">
             <div class="controls" style="margin-bottom: 5px; display: flex; gap: 10px;">
                <button onclick="document.getElementById('{container_id}').resetZoom()" style="padding: 2px 8px; cursor: pointer;">Reset View</button>
                <small style="color: #666;">Scroll to Zoom, Drag to Pan</small>
            </div>
            
            <div id="{container_id}" class="svg-container">
                <div id="{content_id}" class="svg-content">
                    {svg_content.replace('width=', 'data-width=').replace('height=', 'data-height=').replace('<svg', '<svg width="100%" height="100%" preserveAspectRatio="xMidYMid meet"')}
                </div>
            </div>
        </div>

        <script>
        (function() {{
            const container = document.getElementById('{container_id}');
            const content = document.getElementById('{content_id}');
            
            let scale = 1;
            let pointX = 0;
            let pointY = 0;
            let startX = 0;
            let startY = 0;
            let panning = false;

            function setTransform() {{
                content.style.transform = `translate(${{pointX}}px, ${{pointY}}px) scale(${{scale}})`;
            }}

            container.resetZoom = function() {{
                scale = 1;
                pointX = 0;
                pointY = 0;
                setTransform();
            }}

            container.onmousedown = function (e) {{
                e.preventDefault();
                startX = e.clientX - pointX;
                startY = e.clientY - pointY;
                panning = true;
            }};

            container.onmouseup = function (e) {{
                panning = false;
            }};
            
            container.onmouseleave = function (e) {{
                panning = false;
            }};

            container.onmousemove = function (e) {{
                e.preventDefault();
                if (!panning) return;
                pointX = (e.clientX - startX);
                pointY = (e.clientY - startY);
                setTransform();
            }};

            container.onwheel = function (e) {{
                e.preventDefault();
                const rect = container.getBoundingClientRect();
                const xs = (e.clientX - rect.left - pointX) / scale;
                const ys = (e.clientY - rect.top - pointY) / scale;
                const delta = -e.deltaY;
                const factor = 1.1;
                (delta > 0) ? (scale *= factor) : (scale /= factor);
                scale = Math.min(Math.max(0.1, scale), 20);
                pointX = e.clientX - rect.left - xs * scale;
                pointY = e.clientY - rect.top - ys * scale;
                setTransform();
            }};
        }})();
        </script>
        """
        return svg_path, html_preview
    else:
        return None, "<div>Error generating SVG</div>"

# --- Stock Quality Pipeline Handler ---

def on_stock_generate(image, mode, n_colors, progress=gr.Progress()):
    """Handler for stock quality pipeline generation."""
    if image is None:
        return None, None, "Please upload an image first."
    
    progress(0.1, desc="Initializing pipeline...")
    
    try:
        # Convert PIL to numpy array
        img_array = np.array(image)
        if len(img_array.shape) == 3 and img_array.shape[2] == 3:
            img_array = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
        
        # Save temp input
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            tmp_path = tmp.name
        image.save(tmp_path)
        
        progress(0.2, desc="Processing through stock pipeline...")
        
        # Get pipeline
        pipeline = get_stock_pipeline()
        pipeline.mode = mode
        
        # Process
        result = pipeline.process(
            tmp_path,
            output_name=f"stock_{int(time.time())}",
            n_colors=n_colors if n_colors > 0 else None,
            verbose=True
        )
        
        progress(0.9, desc="Generating report...")
        
        # Build report
        if result.success:
            status_icon = "✅"
            status_text = "PASSED"
        else:
            status_icon = "⚠️"
            status_text = "BELOW THRESHOLD"
        
        qa = result.qa_result
        report_lines = [
            f"## {status_icon} {status_text}",
            "",
            f"**Overall Score:** {qa.overall_score:.2%}" if qa else "N/A",
            "",
            "### Similarity Scores" if qa else "",
        ]
        
        if qa and qa.similarity_scores:
            report_lines.extend([
                f"- Pixel: {qa.similarity_scores.get('pixel_similarity', 0):.2%}",
                f"- Edge: {qa.similarity_scores.get('edge_similarity', 0):.2%}",
                f"- SSIM: {qa.similarity_scores.get('ssim_similarity', 0):.2%}",
                "",
            ])
        
        if qa and qa.complexity_analysis:
            ca = qa.complexity_analysis
            report_lines.extend([
                "### Complexity",
                f"- Paths: {ca.get('path_count', 'N/A')}",
                f"- Nodes: {ca.get('total_nodes', 'N/A')}",
                f"- File size: {ca.get('file_size_kb', 'N/A')} KB",
                "",
            ])
        
        report_lines.extend([
            f"### Backend: `{result.backend_used}`",
            f"### Parameters: `{result.best_params}`",
            "",
            f"**Candidates generated:** {len(result.all_candidates)}",
        ])
        
        if qa and qa.violations:
            report_lines.extend([
                "",
                "### ⚠️ Violations",
                *[f"- {v}" for v in qa.violations]
            ])
        
        if qa and qa.recommendations:
            report_lines.extend([
                "",
                "### 💡 Recommendations",
                *[f"- {r}" for r in qa.recommendations]
            ])
        
        report = "\n".join(report_lines)
        
        # Cleanup temp
        try:
            os.unlink(tmp_path)
        except:
            pass
        
        progress(1.0, desc="Done!")
        
        return result.svg_path, result.svg_path, report
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return None, None, f"❌ Error: {str(e)}"

# --- AI Assist Handler ---

def chat_response(message, history):
    # message is dict {'text': str, 'files': list}
    prompt = message['text']
    files = message.get('files', [])
    
    try:
        if not prompt and not files:
            return "Please provide a prompt or image."
            
        svg_code = ai_engine.generate_svg(prompt, files)
        
        if not svg_code or "<svg" not in svg_code:
             return {"text": f"Generation failed or invalid output: {svg_code}", "files": []}

        # Save SVG
        output_dir = "temp_gen"
        os.makedirs(output_dir, exist_ok=True)
        svg_filename = os.path.join(output_dir, f"ai_gen_{int(time.time())}.svg")
        with open(svg_filename, "w", encoding="utf-8") as f:
            f.write(svg_code)
            
        # Try Render for preview
        png_filename = svg_filename.replace('.svg', '.png')
        png_path = ai_engine.render_svg_to_png(svg_code, png_filename)
        
        files_to_return = []
        response_text = "Here is your generated icon."
        
        if png_path and os.path.exists(png_path):
             # Success: PNG and SVG
             files_to_return = [png_path, svg_filename]
        else:
             # Partial Success: SVG only (Rendering failed)
             files_to_return = [svg_filename]
             response_text = "Generated SVG (Preview unavailable due to renderer issue)."

        return {"text": response_text, "files": files_to_return}
        
    except Exception as e:
        print(f"Chat Error: {e}")
        return {"text": f"Error: {e}", "files": []}

# --- GUI Layout ---

with gr.Blocks(title="Icon Vectorizer Pro v3", theme=gr.themes.Soft()) as demo:
    gr.Markdown("# ⚡ Smart Icon Vectorizer (v3)")
    gr.Markdown("**NEW:** Stock Quality Pipeline with QA Gate, Multi-Backend Routing, and Parameter Sweeps")
    
    with gr.Tabs():
        # --- TAB 1: Stock Quality Pipeline (NEW) ---
        with gr.Tab("🏆 Stock Quality"):
            gr.Markdown("""
            ### Optimized for Stock Image Platforms
            This pipeline automatically:
            - Analyzes your image and selects the best vectorization backend
            - Generates multiple candidates with different parameters
            - Evaluates quality (similarity, complexity, seams)
            - Selects the best result and retries if needed
            """)
            
            with gr.Row():
                with gr.Column(scale=1):
                    stock_input = gr.Image(label="Input Image", type="pil", sources=['upload', 'clipboard'])
                    
                    with gr.Group():
                        gr.Markdown("**Pipeline Settings**")
                        stock_mode = gr.Radio(
                            choices=["stock", "quick", "minimal"],
                            value="stock",
                            label="Quality Mode",
                            info="Stock=thorough, Quick=faster, Minimal=basic"
                        )
                        stock_colors = gr.Slider(
                            0, 32, value=0, step=1,
                            label="Color Limit (0 = Auto)",
                            info="Reduce colors for cleaner vectorization"
                        )
                    
                    stock_btn = gr.Button("🚀 GENERATE STOCK-QUALITY SVG", variant="primary", size="lg")
                
                with gr.Column(scale=1):
                    stock_file = gr.File(label="Download SVG")
                    stock_report = gr.Markdown(label="QA Report")
            
            # Hidden state for file path
            stock_path_state = gr.State()
            
            stock_btn.click(
                fn=on_stock_generate,
                inputs=[stock_input, stock_mode, stock_colors],
                outputs=[stock_path_state, stock_file, stock_report]
            )
        
        # --- TAB 2: Standard Procedural Pipeline (existing) ---
        with gr.Tab("⚙️ Manual Pipeline"):
            # State
            upscaled_cache = gr.State()
            
            with gr.Row():
                # Col 1
                with gr.Column(scale=1):
                    input_img = gr.Image(label="Input Image", type="pil", sources=['upload', 'clipboard'])
                    
                    with gr.Group():
                        gr.Markdown("**Pipeline Settings**")
                        chk_upscale = gr.Checkbox(label="AI Upscale (<1000px)", value=True)
                        chk_posterize = gr.Checkbox(label="Posterize (K-Means)", value=True)
                    
                    with gr.Tabs():
                        with gr.Tab("Preprocessing"):
                            s_colors = gr.Slider(2, 64, value=16, step=1, label="Colors")
                            s_sharpness = gr.Slider(0.0, 2.0, value=1.0, step=0.1, label="Sharpness")
                            s_denoise = gr.Slider(0, 10, value=1, step=1, label="Denoise")
                        
                        with gr.Tab("Vectorization"):
                            s_corner = gr.Slider(0, 180, value=45, step=1, label="Corner Sensitivity (Deg)")
                            s_speckle_v = gr.Slider(1, 10, value=4, step=1, label="Smoothing")
                            r_mode = gr.Radio(["spline", "polygon"], value="spline", label="Mode")
                    
                    btn_gen = gr.Button("GENERATE VECTOR", variant="primary", size="lg")

                # Col 2
                with gr.Column(scale=1):
                    with gr.Row():
                        preview_img = gr.Image(label="Raster Preview (Processed)", interactive=False, type="pil")
                    
                    with gr.Row():
                        html_res = gr.HTML(label="Vector Preview")
                    
                    out_file = gr.File(label="Download SVG")
                    
            # Event Wiring (Procedural)
            input_img.upload(fn=on_upload, inputs=[input_img, chk_upscale], outputs=[upscaled_cache, preview_img])
            
            filter_inputs = [upscaled_cache, chk_posterize, s_colors, s_sharpness, s_denoise]
            s_colors.release(fn=on_filter_change, inputs=filter_inputs, outputs=preview_img)
            s_sharpness.release(fn=on_filter_change, inputs=filter_inputs, outputs=preview_img)
            s_denoise.release(fn=on_filter_change, inputs=filter_inputs, outputs=preview_img)
            chk_posterize.change(fn=on_filter_change, inputs=filter_inputs, outputs=preview_img)
            
            btn_gen.click(fn=on_generate_click, inputs=[preview_img, s_corner, s_speckle_v, r_mode], outputs=[out_file, html_res])

        # --- TAB 3: AI Assistant (existing) ---
        with gr.Tab("✨ AI Assist (Ollama)"):
            gr.Markdown("### Generative Icon Designer (Local LLM)")
            gr.Markdown("> ⚠️ **Note:** LLM-generated SVGs are typically simple. For stock-quality icons, use the Stock Quality tab instead.")
            
            # Model Selector
            available = ai_engine.get_models()
            default_model = ai_engine.model_id if ai_engine.model_id in available else (available[0] if available else None)
            
            dd_model = gr.Dropdown(
                choices=available, 
                value=default_model, 
                label="Ollama Model", 
                interactive=True,
                allow_custom_value=True
            )
            
            def on_model_change(new_model):
                ai_engine.set_model(new_model)
                return f"Model set to {new_model}"
            
            dd_model.change(fn=on_model_change, inputs=dd_model, outputs=None)
            
            gr.ChatInterface(
                fn=chat_response,
                multimodal=True,
                title="AI Designer Chat",
                description="Describe an icon (e.g., 'minimalist fox logo') or upload a sketch.",
                additional_inputs=[],
            )

if __name__ == "__main__":
    demo.launch(inbrowser=True)
