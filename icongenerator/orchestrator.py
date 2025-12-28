import os
import cv2
import numpy as np
import tempfile
from pathlib import Path

from icongenerator.preprocessing.image_loader import ImageLoader
from icongenerator.preprocessing.denoiser import Denoiser
from icongenerator.preprocessing.upscaler import Upscaler
from icongenerator.preprocessing.quantizer import ColorQuantizer
from icongenerator.vectorization.vtracer_wrapper import VTracerWrapper
from icongenerator.vectorization.potrace_wrapper import PotraceWrapper
from icongenerator.postprocessing.geometry_processor import GeometryProcessor
from icongenerator.postprocessing.svgo_optimizer import SVGOOptimizer

class Orchestrator:
    def __init__(self):
        self.image_loader = ImageLoader()
        self.denoiser = Denoiser()
        self.upscaler = Upscaler()
        self.quantizer = ColorQuantizer()
        self.vtracer = VTracerWrapper()
        self.potrace = PotraceWrapper()
        self.geometry = GeometryProcessor()
        self.svgo = SVGOOptimizer()

    def process(self, input_path: str, output_path: str, fidelity: str = 'High', mode: str = 'Icon'):
        """
        Main processing method.
        """
        print(f"--- Starting processing for {input_path} ---")
        
        # 1. Load Image
        try:
            image = self.image_loader.load(input_path)
            orig_h, orig_w = image.shape[:2]
            print(f"Loaded image: {orig_w}x{orig_h}")
        except Exception as e:
            print(f"Error loading image: {e}")
            return

        # 2. Analyze (Simple Router Logic)
        # Check standard deviation of colors to guess complexity/contrast?
        # Count unique colors?
        unique_colors = len(np.unique(image.reshape(-1, image.shape[2]), axis=0))
        print(f"Unique colors (approx): {unique_colors}")
        
        # 3. Preprocessing
        # Denoise
        print("Applying Denoising...")
        processed_image = self.denoiser.apply_median_filter(image)
        
        # Upscale if needed
        h, w = processed_image.shape[:2]
        if w < 512 or h < 512:
            print(f"Image small ({w}x{h}), Upscaling...")
            processed_image = self.upscaler.upscale(processed_image)
            print(f"New resolution: {processed_image.shape[1]}x{processed_image.shape[0]}")
        
        # Quantize
        # If Potrace is target (Binary), we might skip complex quantization and just threshold, 
        # but quantization helps clean up artifacts first.
        # "Implementation: ... Convert RGB -> CIELAB -> MiniBatchKMeans -> Return to RGB."
        # Elbow method used if n_colors not specified.
        # For icons, hard limit of 16-32 colors is suggested.
        
        print("Applying Color Quantization...")
        # If it's effectively binary/bw, maybe fewer colors?
        # Let's let the elbow method decide or cap at 32.
        processed_image = self.quantizer.quantize(processed_image, max_colors=32)

        # 4. Routing & Vectorization
        # Logic: If < 3 colors and high contrast -> Potrace
        # How to check high contrast?
        # For now, if unique_colors < 3 (after quantization maybe?) let's re-check or guess.
        # Actually Potrace is specifically for binary/bw.
        # If mode is 'Icon', we usually want Color (VTracer).
        # Let's support a flag or guess.
        
        is_binary_candidate = False
        # converting to gray and checking deviations?
        # If user passed mode='Logo' maybe? 
        # 'agents.md': "If image has < 3 colors and high contrast -> route to Potrace Strategy."
        
        # Re-calc unique colors after quantization
        unique_colors_post = len(np.unique(processed_image.reshape(-1, processed_image.shape[2]), axis=0))
        if unique_colors_post <= 3: 
             is_binary_candidate = True 
             # We could check if colors are BW, but VTracer handles color too. 
             # Potrace is only for BW. We must be sure we want BW output.
        
        # For this implementation, I will prefer VTracer unless it's strictly BW.
        # Or if we detect it is grayscale.
        
        # Temporary file for Preprocessed Image
        # VTracer reads from file.
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp_img:
            tmp_path = tmp_img.name
            
        self.image_loader.save(tmp_path, processed_image)
        
        svg_output_path = output_path # Intermediate file
        
        # Vectorize
        success = False
        if is_binary_candidate and mode == 'Logo': # Only use potrace if logo and low color?
             print("Routing to: Potrace (Binary)")
             # Potrace wrapper takes numpy array
             success = self.potrace.convert(processed_image, output_path)
             # Potrace wrapper wrote to output_path
        else:
             print("Routing to: VTracer (Geometric High-Fidelity)")
             success = self.vtracer.convert(tmp_path, output_path, is_color=True)
        
        # Cleanup tmp
        try:
             Path(tmp_path).unlink()
        except:
             pass
             
        if not success:
            print("Vectorization failed.")
            return

        # 5. Post-processing
        print("Post-processing (Geometry)...")
        with open(output_path, 'r', encoding='utf-8') as f:
            svg_content = f.read()
            
        # Flatten and Simplify
        # Only flatten if using VTracer (stacked). Potrace output is usually just paths.
        do_flatten = True # VTracer produces stacked
        if is_binary_candidate and mode == 'Logo':
             do_flatten = False
             
        optimized_svg = self.geometry.process(svg_content, flatten=do_flatten, simplify=True)
        
        # 6. Final Optimization (SVGO)
        print("Final Optimization (SVGO)...")
        final_svg = self.svgo.optimize(optimized_svg)
        
        # Save final
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(final_svg)
            
        print(f"--- Success! Output saved to {output_path} ---")

