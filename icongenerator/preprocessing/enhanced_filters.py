"""
Enhanced image preprocessing filters for stock-quality icon vectorization.
Provides edge-preserving denoising, morphological cleanup, and alpha normalization.
"""

import cv2
import numpy as np
from typing import Tuple, Optional
from PIL import Image


def bilateral_denoise(
    image: np.ndarray,
    d: int = 9,
    sigma_color: float = 75,
    sigma_space: float = 75
) -> np.ndarray:
    """
    Edge-preserving denoising using bilateral filter.
    Better than median blur for preserving sharp edges while removing noise.
    
    Args:
        image: Input image (BGR)
        d: Diameter of pixel neighborhood (larger = slower but better)
        sigma_color: Filter sigma in color space
        sigma_space: Filter sigma in coordinate space
        
    Returns:
        Denoised image
    """
    return cv2.bilateralFilter(image, d, sigma_color, sigma_space)


def morphological_cleanup(
    image: np.ndarray,
    operation: str = "close",
    kernel_size: int = 3,
    iterations: int = 1
) -> np.ndarray:
    """
    Apply morphological operations to clean up edges.
    
    Operations:
    - 'close': Fill small holes/gaps in shapes (dilate then erode)
    - 'open': Remove small noise/specks (erode then dilate)
    - 'gradient': Highlight edges
    
    Args:
        image: Input image
        operation: 'close', 'open', or 'gradient'
        kernel_size: Size of structuring element
        iterations: Number of times to apply
        
    Returns:
        Processed image
    """
    kernel = np.ones((kernel_size, kernel_size), np.uint8)
    
    if operation == "close":
        return cv2.morphologyEx(image, cv2.MORPH_CLOSE, kernel, iterations=iterations)
    elif operation == "open":
        return cv2.morphologyEx(image, cv2.MORPH_OPEN, kernel, iterations=iterations)
    elif operation == "gradient":
        return cv2.morphologyEx(image, cv2.MORPH_GRADIENT, kernel, iterations=iterations)
    else:
        raise ValueError(f"Unknown operation: {operation}")


def normalize_alpha_background(
    image: np.ndarray,
    background_color: Tuple[int, int, int] = (255, 255, 255)
) -> Tuple[np.ndarray, Optional[np.ndarray]]:
    """
    Normalize image with transparency to flat background.
    Returns both the composited image and the original alpha mask.
    
    Args:
        image: Input image (BGR or BGRA)
        background_color: Background color for compositing (BGR)
        
    Returns:
        Tuple of (composited BGR image, alpha mask or None)
    """
    if image.shape[2] == 4:
        # Has alpha channel
        bgr = image[:, :, :3]
        alpha = image[:, :, 3]
        
        # Create background
        background = np.full(bgr.shape, background_color, dtype=np.uint8)
        
        # Alpha blend
        alpha_norm = alpha.astype(float) / 255.0
        alpha_3ch = np.stack([alpha_norm] * 3, axis=2)
        
        composited = (bgr * alpha_3ch + background * (1 - alpha_3ch)).astype(np.uint8)
        
        return composited, alpha
    else:
        # No alpha, return as-is
        return image, None


def remove_jpeg_artifacts(
    image: np.ndarray,
    strength: int = 10
) -> np.ndarray:
    """
    Remove JPEG compression artifacts using Non-local Means Denoising.
    
    Args:
        image: Input image (BGR)
        strength: Filter strength (higher = more aggressive, default 10)
        
    Returns:
        Cleaned image
    """
    return cv2.fastNlMeansDenoisingColored(image, None, strength, strength, 7, 21)


def adaptive_sharpen(
    image: np.ndarray,
    strength: float = 1.0,
    radius: float = 2.0
) -> np.ndarray:
    """
    Adaptive sharpening using unsharp mask.
    
    Args:
        image: Input image
        strength: Sharpening strength (0.0 to 2.0 typical)
        radius: Gaussian blur radius
        
    Returns:
        Sharpened image
    """
    if strength <= 0:
        return image
    
    # Create Gaussian blur
    blurred = cv2.GaussianBlur(image, (0, 0), radius)
    
    # Unsharp mask: original + strength * (original - blurred)
    sharpened = cv2.addWeighted(image, 1.0 + strength, blurred, -strength, 0)
    
    return np.clip(sharpened, 0, 255).astype(np.uint8)


def auto_levels(image: np.ndarray) -> np.ndarray:
    """
    Automatically adjust levels (contrast stretch) per channel.
    Helps with faded or low-contrast images.
    
    Args:
        image: Input image (BGR)
        
    Returns:
        Contrast-adjusted image
    """
    result = np.zeros_like(image)
    
    for i in range(3):
        channel = image[:, :, i]
        
        # Find min/max excluding outliers
        p2 = np.percentile(channel, 2)
        p98 = np.percentile(channel, 98)
        
        # Stretch
        if p98 > p2:
            stretched = (channel - p2) * (255.0 / (p98 - p2))
            result[:, :, i] = np.clip(stretched, 0, 255).astype(np.uint8)
        else:
            result[:, :, i] = channel
    
    return result


def detect_is_pixel_art(
    image: np.ndarray,
    max_colors: int = 32,
    edge_sharpness_threshold: float = 0.8
) -> bool:
    """
    Detect if image is pixel art (limited colors, hard edges).
    Useful for choosing nearest-neighbor vs Lanczos upscaling.
    
    Args:
        image: Input image (BGR)
        max_colors: Maximum unique colors for pixel art classification
        edge_sharpness_threshold: How sharp edges should be (0-1)
        
    Returns:
        True if likely pixel art
    """
    # Count unique colors (after slight tolerance)
    # Reduce to 6-bit per channel for tolerance
    reduced = (image // 4) * 4
    colors = np.unique(reduced.reshape(-1, reduced.shape[2]), axis=0)
    unique_count = len(colors)
    
    if unique_count > max_colors:
        return False
    
    # Check edge sharpness
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Sobel edges
    sobelx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    sobely = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    edges = np.sqrt(sobelx**2 + sobely**2)
    
    # For pixel art, edges should be very sharp (high values, not gradual)
    edge_vals = edges[edges > 10]  # Only consider actual edges
    
    if len(edge_vals) == 0:
        return True  # No edges = simple solid colors
    
    # Calculate sharpness: ratio of high vs medium edge values
    high_edges = np.sum(edge_vals > 100)
    medium_edges = np.sum((edge_vals > 30) & (edge_vals <= 100))
    
    if medium_edges == 0:
        return True
    
    sharpness = high_edges / (high_edges + medium_edges)
    
    return sharpness >= edge_sharpness_threshold


def smart_upscale_resize(
    image: np.ndarray,
    target_size: int = 1024,
    force_method: str = None
) -> np.ndarray:
    """
    Intelligently upscale image using appropriate method.
    
    Args:
        image: Input image
        target_size: Target maximum dimension
        force_method: 'nearest', 'lanczos', or None for auto-detect
        
    Returns:
        Upscaled image
    """
    h, w = image.shape[:2]
    current_max = max(h, w)
    
    if current_max >= target_size:
        return image  # Already large enough
    
    scale = target_size / current_max
    new_w = int(w * scale)
    new_h = int(h * scale)
    
    # Choose interpolation method
    if force_method == "nearest":
        interp = cv2.INTER_NEAREST
    elif force_method == "lanczos":
        interp = cv2.INTER_LANCZOS4
    else:
        # Auto-detect
        if detect_is_pixel_art(image):
            interp = cv2.INTER_NEAREST
        else:
            interp = cv2.INTER_LANCZOS4
    
    return cv2.resize(image, (new_w, new_h), interpolation=interp)


class EnhancedPreprocessor:
    """
    Complete preprocessing pipeline for stock-quality vectorization.
    """
    
    def __init__(
        self,
        denoise_strength: int = 10,
        sharpen_strength: float = 0.5,
        morphological_cleanup: bool = True,
        auto_levels: bool = True,
        target_upscale_size: int = 1024
    ):
        self.denoise_strength = denoise_strength
        self.sharpen_strength = sharpen_strength
        self.do_morphological = morphological_cleanup
        self.do_auto_levels = auto_levels
        self.target_size = target_upscale_size
    
    def process(
        self,
        image: np.ndarray,
        skip_upscale: bool = False
    ) -> Tuple[np.ndarray, dict]:
        """
        Run full preprocessing pipeline.
        
        Args:
            image: Input image (BGR or BGRA)
            skip_upscale: Skip upscaling step
            
        Returns:
            Tuple of (processed image, info dict)
        """
        info = {
            "original_size": image.shape[:2],
            "had_alpha": False,
            "is_pixel_art": False,
            "steps_applied": []
        }
        
        # 1. Alpha normalization
        processed, alpha = normalize_alpha_background(image)
        info["had_alpha"] = alpha is not None
        info["steps_applied"].append("alpha_normalize")
        
        # 2. Detect pixel art
        info["is_pixel_art"] = detect_is_pixel_art(processed)
        
        # 3. Upscale if needed
        if not skip_upscale:
            h, w = processed.shape[:2]
            if max(h, w) < self.target_size:
                method = "nearest" if info["is_pixel_art"] else None
                processed = smart_upscale_resize(processed, self.target_size, method)
                info["steps_applied"].append(f"upscale_to_{self.target_size}")
        
        # 4. Denoise
        if self.denoise_strength > 0:
            # Use bilateral for pixel art (preserves edges), NLM for photos
            if info["is_pixel_art"]:
                processed = bilateral_denoise(processed)
            else:
                processed = remove_jpeg_artifacts(processed, self.denoise_strength)
            info["steps_applied"].append("denoise")
        
        # 5. Auto levels
        if self.do_auto_levels:
            processed = auto_levels(processed)
            info["steps_applied"].append("auto_levels")
        
        # 6. Morphological cleanup
        if self.do_morphological:
            processed = morphological_cleanup(processed, "close", kernel_size=3)
            info["steps_applied"].append("morphological_close")
        
        # 7. Sharpen
        if self.sharpen_strength > 0:
            processed = adaptive_sharpen(processed, self.sharpen_strength)
            info["steps_applied"].append("sharpen")
        
        info["final_size"] = processed.shape[:2]
        
        return processed, info


def preprocess_for_vectorization(
    image: np.ndarray,
    preset: str = "icon"
) -> np.ndarray:
    """
    Quick preprocessing helper with presets.
    
    Presets:
    - 'icon': Flat-color icon optimization
    - 'photo': Photograph/complex image
    - 'pixel': Pixel art preservation
    - 'minimal': Light processing only
    
    Args:
        image: Input image
        preset: Preset name
        
    Returns:
        Processed image
    """
    presets = {
        "icon": EnhancedPreprocessor(
            denoise_strength=10,
            sharpen_strength=0.5,
            morphological_cleanup=True,
            auto_levels=True,
            target_upscale_size=1024
        ),
        "photo": EnhancedPreprocessor(
            denoise_strength=15,
            sharpen_strength=0.3,
            morphological_cleanup=False,
            auto_levels=True,
            target_upscale_size=1024
        ),
        "pixel": EnhancedPreprocessor(
            denoise_strength=0,
            sharpen_strength=0,
            morphological_cleanup=False,
            auto_levels=False,
            target_upscale_size=512
        ),
        "minimal": EnhancedPreprocessor(
            denoise_strength=5,
            sharpen_strength=0.2,
            morphological_cleanup=False,
            auto_levels=False,
            target_upscale_size=0
        )
    }
    
    processor = presets.get(preset, presets["icon"])
    result, _ = processor.process(image)
    
    return result
