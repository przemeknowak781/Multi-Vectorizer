import cv2
import numpy as np
import torch
import os
from pathlib import Path
from typing import Optional

# Attempt to import RealESRGAN dependencies
try:
    from basicsr.archs.rrdbnet_arch import RRDBNet
    from realesrgan import RealESRGANer
    HAS_REALESRGAN = True
except ImportError as e:
    HAS_REALESRGAN = False
    print(f"Warning: RealESRGAN dependencies missing: {e}")

class Upscaler:
    def __init__(self, model_name: str = "RealESRGAN_x4plus", tile: int = 0, device: Optional[str] = None):
        """
        Initialize the Upscaler.
        model_name: Supported models: 'RealESRGAN_x4plus'
        tile: Tile size for tile processing (0 for no tiling)
        """
        self.enabled = HAS_REALESRGAN
        self.device = device if device else ('cuda' if torch.cuda.is_available() else 'cpu')
        self.model_name = model_name
        self.tile = tile
        self.upsampler = None
        self.scale = 4 # Default for x4plus
        
        if self.enabled:
            self._init_model()
            
    def _init_model(self):
        # We assume weights are in a 'weights' directory relative to project root or current dir
        weights_dir = Path("weights")
        weights_dir.mkdir(exist_ok=True)
        model_path = weights_dir / f"{self.model_name}.pth"
        
        if not model_path.exists():
            print(f"Model weights not found at {model_path}. Please download them.")
            # In a real scenario, we might download automatically here.
            # URL: https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth
            self.enabled = False
            return
            
        model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
        
        self.upsampler = RealESRGANer(
            scale=self.scale,
            model_path=str(model_path),
            model=model,
            tile=self.tile,
            tile_pad=10,
            pre_pad=0,
            half=False, # Use fp32 for consistency
            device=self.device,
        )

    def upscale(self, image: np.ndarray) -> np.ndarray:
        """
        Upscale the image.
        If RealESRGAN is not available or initialized, falls back to Lanczos resizing.
        """
        if not self.enabled or self.upsampler is None:
            # Fallback
            h, w = image.shape[:2]
            print("Upscaler disabled or not initialized. Using simple resize.")
            return cv2.resize(image, (w * self.scale, h * self.scale), interpolation=cv2.INTER_LANCZOS4)
        
        # RealESRGAN expects BGR image (OpenCV format) with 3 channels usually.
        # If alpha is present, RealESRGANer supports simple alpha handling (alpha_upsampler) but we can do it manually or rely on library.
        # The library's enhance method handles it if we pass it correctly? 
        # Actually RealESRGANer.enhance expects img (H, W, C).
        
        try:
            output, _ = self.upsampler.enhance(image, outscale=self.scale)
            return output
        except Exception as e:
            print(f"Upscaling failed: {e}. Falling back to resize.")
            h, w = image.shape[:2]
            return cv2.resize(image, (w * self.scale, h * self.scale), interpolation=cv2.INTER_LANCZOS4)
