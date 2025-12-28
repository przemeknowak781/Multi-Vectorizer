"""
Enhanced VTracer wrapper with full parameter control for stock-quality vectorization.
Supports all VTracer options and parameter sweeps for optimal results.
"""

from pathlib import Path
import vtracer
import os
import tempfile
from typing import Optional, List
from dataclasses import dataclass
from PIL import Image
import numpy as np
import cv2


@dataclass
class VTracerParams:
    """
    VTracer parameter configuration.
    
    Parameters:
        colormode: 'color' or 'binary'
        hierarchical: 'stacked' (prevents gaps) or 'cutout'
        mode: 'spline' (smooth curves), 'polygon' (angular), or 'pixel'
        filter_speckle: Remove speckles smaller than this (pixels)
        corner_threshold: Angle threshold for corners (degrees 0-180)
        path_precision: Decimal precision for path coordinates
        color_precision: Number of significant bits for color (1-8)
        layer_difference: Color difference between layers
        segment_length: Approximate segment length
        splice_threshold: Angle threshold for splicing curves
        gradient_step: Color gradient step size
    """
    colormode: str = 'color'
    hierarchical: str = 'stacked'
    mode: str = 'spline'
    filter_speckle: int = 4
    corner_threshold: int = 45
    path_precision: int = 4
    color_precision: int = 6
    layer_difference: int = 16
    segment_length: float = 4.0
    splice_threshold: int = 45
    gradient_step: int = 0  # 0 = disabled


# Preset configurations
VTRACER_PRESETS = {
    "default": VTracerParams(),
    "poster": VTracerParams(
        colormode='color',
        hierarchical='stacked',
        mode='spline',
        filter_speckle=4,
        corner_threshold=45,
        path_precision=4,
        color_precision=6,
        gradient_step=0
    ),
    "photo": VTracerParams(
        colormode='color',
        hierarchical='stacked',
        mode='spline',
        filter_speckle=2,
        corner_threshold=60,
        path_precision=6,
        color_precision=8,
        layer_difference=8,
        gradient_step=8
    ),
    "sharp": VTracerParams(
        colormode='color',
        hierarchical='stacked',
        mode='polygon',
        filter_speckle=2,
        corner_threshold=20,
        path_precision=4,
        color_precision=6
    ),
    "smooth": VTracerParams(
        colormode='color',
        hierarchical='stacked',
        mode='spline',
        filter_speckle=8,
        corner_threshold=60,
        path_precision=3,
        color_precision=5,
        segment_length=6.0
    ),
    "minimal": VTracerParams(
        colormode='color',
        hierarchical='stacked',
        mode='spline',
        filter_speckle=12,
        corner_threshold=45,
        path_precision=2,
        color_precision=4,
        layer_difference=24
    ),
    "bw": VTracerParams(
        colormode='binary',
        hierarchical='stacked',
        mode='spline',
        filter_speckle=4,
        corner_threshold=30
    )
}


class VTracerWrapper:
    """
    Enhanced VTracer wrapper with full parameter control and sweep support.
    """
    
    def __init__(self):
        """Initialize wrapper with default configuration."""
        pass
    
    def convert(
        self,
        input_path: str,
        output_path: str,
        params: VTracerParams = None
    ) -> bool:
        """
        Convert raster image to SVG using VTracer.
        
        Args:
            input_path: Path to input image (PNG/JPG)
            output_path: Path to output SVG
            params: VTracer parameters (uses defaults if None)
            
        Returns:
            True if successful
        """
        inp = Path(input_path)
        out = Path(output_path)
        
        if not inp.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")
        
        # Ensure output directory exists
        out.parent.mkdir(parents=True, exist_ok=True)
        
        params = params or VTracerParams()
        
        try:
            vtracer.convert_image_to_svg_py(
                str(inp),
                str(out),
                colormode=params.colormode,
                hierarchical=params.hierarchical,
                mode=params.mode,
                filter_speckle=params.filter_speckle,
                corner_threshold=params.corner_threshold,
                path_precision=params.path_precision,
                color_precision=params.color_precision,
                layer_difference=params.layer_difference,
                segment_length=params.segment_length,
                splice_threshold=params.splice_threshold
            )
            return True
        except Exception as e:
            print(f"VTracer conversion failed: {e}")
            return False
    
    def convert_image(
        self,
        image: np.ndarray,
        output_path: str,
        params: VTracerParams = None
    ) -> bool:
        """
        Convert numpy array image to SVG.
        
        Args:
            image: Input image (BGR numpy array)
            output_path: Path to output SVG
            params: VTracer parameters
            
        Returns:
            True if successful
        """
        # Save to temp file
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            # Convert BGR to RGB and save
            if len(image.shape) == 3 and image.shape[2] == 3:
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                rgb = image
            
            Image.fromarray(rgb).save(tmp_path)
            
            return self.convert(tmp_path, output_path, params)
        finally:
            # Cleanup
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
    
    def convert_pil(
        self,
        image: Image.Image,
        output_path: str,
        params: VTracerParams = None
    ) -> bool:
        """
        Convert PIL Image to SVG.
        
        Args:
            image: PIL Image
            output_path: Output SVG path
            params: VTracer parameters
            
        Returns:
            True if successful
        """
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            tmp_path = tmp.name
        
        try:
            image.save(tmp_path)
            return self.convert(tmp_path, output_path, params)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
    
    def convert_with_preset(
        self,
        input_path: str,
        output_path: str,
        preset: str = "poster"
    ) -> bool:
        """
        Convert using a named preset.
        
        Args:
            input_path: Input image path
            output_path: Output SVG path
            preset: Preset name
            
        Returns:
            True if successful
        """
        params = VTRACER_PRESETS.get(preset, VTRACER_PRESETS["default"])
        return self.convert(input_path, output_path, params)
    
    def generate_candidates(
        self,
        input_path: str,
        output_dir: str,
        presets: List[str] = None,
        sweep_params: dict = None
    ) -> List[str]:
        """
        Generate multiple SVG candidates with different parameters.
        
        Args:
            input_path: Input image path
            output_dir: Directory to save candidates
            presets: List of preset names to try
            sweep_params: Optional parameter sweep dict, e.g.:
                         {"corner_threshold": [20, 30, 45], "filter_speckle": [2, 4, 8]}
            
        Returns:
            List of generated SVG file paths
        """
        os.makedirs(output_dir, exist_ok=True)
        candidates = []
        
        # Generate from presets
        if presets:
            for preset in presets:
                params = VTRACER_PRESETS.get(preset)
                if params:
                    output_path = os.path.join(output_dir, f"vtracer_{preset}.svg")
                    if self.convert(input_path, output_path, params):
                        candidates.append(output_path)
        
        # Generate from parameter sweep
        if sweep_params:
            import itertools
            
            # Extract keys and value lists
            keys = list(sweep_params.keys())
            value_lists = list(sweep_params.values())
            
            # Generate all combinations
            for i, combo in enumerate(itertools.product(*value_lists)):
                # Create params from combination
                param_dict = dict(zip(keys, combo))
                params = VTracerParams(**{
                    **VTRACER_PRESETS["default"].__dict__,
                    **param_dict
                })
                
                # Create unique filename
                param_str = "_".join(f"{k}{v}" for k, v in param_dict.items())
                output_path = os.path.join(output_dir, f"vtracer_sweep_{i}_{param_str[:30]}.svg")
                
                if self.convert(input_path, output_path, params):
                    candidates.append(output_path)
        
        return candidates


# Default sweep configuration for stock-quality icons
STOCK_QUALITY_SWEEP = {
    "corner_threshold": [20, 35, 50],
    "filter_speckle": [2, 4, 8],
    "path_precision": [3, 4],
}
