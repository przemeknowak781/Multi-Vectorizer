"""
Enhanced Potrace wrapper with configurable parameters for stock-quality vectorization.
Supports all major Potrace options for fine-tuning output quality.
"""

import numpy as np
import subprocess
import cv2
import tempfile
import os
from pathlib import Path
from typing import Optional
from dataclasses import dataclass


@dataclass
class PotraceParams:
    """
    Potrace parameter configuration.
    
    Parameters:
        threshold: Binarization threshold (0-255 or 'auto')
        turd_size: Speckle removal - suppress speckles up to this size (pixels)
        alpha_max: Corner smoothness (0 = polygon, 1.0 = smooth, 1.333 = very smooth)
        opt_curve: Enable curve optimization
        opt_tolerance: Curve optimization tolerance (lower = more accurate, higher = simpler)
        blacklevel: For auto threshold, percentage to consider black (0.0-1.0)
        invert: Invert the input bitmap
    """
    threshold: int = 128
    auto_threshold: bool = False
    turd_size: int = 2
    alpha_max: float = 1.0
    opt_curve: bool = True
    opt_tolerance: float = 0.2
    blacklevel: float = 0.5
    invert: bool = False


# Common presets
POTRACE_PRESETS = {
    "default": PotraceParams(),
    "smooth": PotraceParams(alpha_max=1.333, opt_tolerance=0.5),
    "sharp": PotraceParams(alpha_max=0.0, opt_tolerance=0.1),
    "clean": PotraceParams(turd_size=5, alpha_max=1.0, opt_tolerance=0.3),
    "detailed": PotraceParams(turd_size=0, alpha_max=0.5, opt_tolerance=0.1),
}


class PotraceWrapper:
    """
    Wrapper for Potrace binary with enhanced parameter control.
    Requires 'potrace' to be installed and in PATH.
    Download from: https://potrace.sourceforge.net/
    """
    
    def __init__(self):
        self.potrace_available = self._check_potrace()
        if not self.potrace_available:
            print("Warning: Potrace not found in PATH. Binary tracing will be unavailable.")
    
    def _check_potrace(self) -> bool:
        """Check if potrace binary is available."""
        try:
            startupinfo = None
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            
            result = subprocess.run(
                ['potrace', '--version'],
                capture_output=True,
                startupinfo=startupinfo
            )
            return result.returncode == 0
        except FileNotFoundError:
            return False
        except Exception:
            return False
    
    def is_available(self) -> bool:
        """Check if Potrace is available."""
        return self.potrace_available
    
    def convert(
        self,
        image: np.ndarray,
        output_path: str,
        params: PotraceParams = None
    ) -> bool:
        """
        Convert a grayscale/binary image to SVG using Potrace.
        
        Args:
            image: Input image (BGR or grayscale)
            output_path: Output SVG file path
            params: Potrace parameters (uses defaults if None)
            
        Returns:
            True if successful, False otherwise
        """
        if not self.potrace_available:
            print("Error: Potrace not available")
            return False
        
        params = params or PotraceParams()
        
        # 1. Prepare grayscale image
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()
        
        # 2. Binarization
        if params.auto_threshold:
            # Otsu's method for automatic threshold
            _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        else:
            _, binary = cv2.threshold(gray, params.threshold, 255, cv2.THRESH_BINARY)
        
        if params.invert:
            binary = 255 - binary
        
        # 3. Save to temp PBM/PGM file (Potrace's native format)
        # PGM is grayscale, PBM is binary
        with tempfile.NamedTemporaryFile(suffix='.pgm', delete=False) as tmp:
            tmp_path = tmp.name
        
        # Write PGM (P5 = binary grayscale)
        h, w = binary.shape
        with open(tmp_path, 'wb') as f:
            f.write(f'P5\n{w} {h}\n255\n'.encode())
            f.write(binary.tobytes())
        
        try:
            # 4. Build Potrace command
            cmd = ['potrace', '-s']  # -s = SVG output
            
            # Output file
            cmd.extend(['-o', output_path])
            
            # Parameters
            cmd.extend(['--turdsize', str(params.turd_size)])
            cmd.extend(['--alphamax', str(params.alpha_max)])
            
            if params.opt_curve:
                cmd.append('--opticurve')
                cmd.extend(['--opttolerance', str(params.opt_tolerance)])
            else:
                cmd.append('--longcurve')
            
            cmd.extend(['--blacklevel', str(params.blacklevel)])
            
            # Input file
            cmd.append(tmp_path)
            
            # 5. Execute
            startupinfo = None
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                startupinfo=startupinfo
            )
            
            if result.returncode != 0:
                print(f"Potrace error: {result.stderr.decode()}")
                return False
            
            return os.path.exists(output_path)
            
        except subprocess.CalledProcessError as e:
            print(f"Potrace failed: {e}")
            return False
        except Exception as e:
            print(f"Potrace error: {e}")
            return False
        finally:
            # Cleanup temp file
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except:
                pass
    
    def convert_with_preset(
        self,
        image: np.ndarray,
        output_path: str,
        preset: str = "default"
    ) -> bool:
        """
        Convert using a named preset.
        
        Args:
            image: Input image
            output_path: Output SVG path
            preset: Preset name ('default', 'smooth', 'sharp', 'clean', 'detailed')
            
        Returns:
            True if successful
        """
        params = POTRACE_PRESETS.get(preset, POTRACE_PRESETS["default"])
        return self.convert(image, output_path, params)
    
    def generate_candidates(
        self,
        image: np.ndarray,
        output_dir: str,
        presets: list = None
    ) -> list:
        """
        Generate multiple SVG candidates with different parameters.
        
        Args:
            image: Input image
            output_dir: Directory to save candidates
            presets: List of preset names or PotraceParams objects
            
        Returns:
            List of generated SVG file paths
        """
        os.makedirs(output_dir, exist_ok=True)
        
        if presets is None:
            presets = list(POTRACE_PRESETS.keys())
        
        candidates = []
        
        for i, preset in enumerate(presets):
            if isinstance(preset, str):
                params = POTRACE_PRESETS.get(preset, PotraceParams())
                name = preset
            else:
                params = preset
                name = f"custom_{i}"
            
            output_path = os.path.join(output_dir, f"potrace_{name}.svg")
            
            if self.convert(image, output_path, params):
                candidates.append(output_path)
        
        return candidates
