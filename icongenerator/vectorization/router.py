"""
Backend Router for intelligent vectorization backend selection.
Analyzes image characteristics and routes to the most appropriate vectorizer.
"""

import cv2
import numpy as np
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass
from enum import Enum


class BackendType(Enum):
    """Available vectorization backends."""
    POTRACE = "potrace"
    VTRACER = "vtracer"
    VTRACER_PHOTO = "vtracer_photo"
    # Future: VECTORIZER_AI = "vectorizer_ai"


@dataclass
class ImageStats:
    """
    Statistics about an image for routing decisions.
    """
    width: int
    height: int
    has_alpha: bool
    unique_colors: int
    is_grayscale: bool
    is_binary: bool
    gradient_likelihood: float  # 0-1, higher = more gradients
    edge_softness: float  # 0-1, higher = softer/anti-aliased edges
    dominant_colors: List[Tuple[int, int, int]]


def analyze_image(image: np.ndarray) -> ImageStats:
    """
    Analyze image characteristics for backend routing.
    
    Args:
        image: Input image (BGR or BGRA)
        
    Returns:
        ImageStats with analysis results
    """
    h, w = image.shape[:2]
    
    # Check for alpha channel
    has_alpha = image.shape[2] == 4 if len(image.shape) == 3 else False
    
    # Get BGR only
    if has_alpha:
        bgr = image[:, :, :3]
    else:
        bgr = image if len(image.shape) == 3 else cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    
    # Convert to grayscale for some checks
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    
    # Check if grayscale (R == G == B for all pixels, approximately)
    b, g, r = cv2.split(bgr)
    color_variance = np.mean(np.abs(r.astype(int) - g.astype(int))) + \
                    np.mean(np.abs(g.astype(int) - b.astype(int)))
    is_grayscale = color_variance < 5
    
    # Check if binary (only 2 distinct values)
    unique_gray = np.unique(gray)
    is_binary = len(unique_gray) <= 3  # Allow for minor anti-aliasing
    
    # Count unique colors (with tolerance)
    # Reduce precision for faster counting
    reduced = (bgr // 8) * 8  # 32 levels per channel
    colors_flat = reduced.reshape(-1, 3)
    unique_colors = len(np.unique(colors_flat, axis=0))
    
    # Gradient likelihood (many similar colors = likely gradient)
    # Sample and check color distribution smoothness
    sample_size = min(10000, h * w)
    indices = np.random.choice(h * w, sample_size, replace=False)
    sample = colors_flat[indices]
    
    # Calculate color distances between neighbors (after sorting)
    sorted_colors = sample[np.lexsort(sample.T)]
    if len(sorted_colors) > 1:
        distances = np.sqrt(np.sum(np.diff(sorted_colors, axis=0) ** 2, axis=1))
        # Many small distances = gradient
        small_distances = np.sum(distances < 20) / len(distances)
        gradient_likelihood = min(1.0, small_distances * 2)
    else:
        gradient_likelihood = 0.0
    
    # Edge softness (anti-aliasing detection)
    # Use Sobel and check for gradual vs sharp edges
    sobelx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    sobely = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    edges = np.sqrt(sobelx**2 + sobely**2)
    
    # Sharp edges have high values concentrated; soft edges spread
    edge_pixels = edges[edges > 20]
    if len(edge_pixels) > 0:
        high_edges = np.sum(edge_pixels > 100)
        medium_edges = np.sum((edge_pixels > 40) & (edge_pixels <= 100))
        edge_softness = medium_edges / (high_edges + medium_edges + 1)
    else:
        edge_softness = 0.0
    
    # Find dominant colors (for palette information)
    # Simple K-means on sample
    from sklearn.cluster import MiniBatchKMeans
    
    n_dominant = min(5, unique_colors)
    if n_dominant >= 2:
        kmeans = MiniBatchKMeans(n_clusters=n_dominant, random_state=42, n_init=3)
        kmeans.fit(sample)
        dominant_colors = [tuple(c.astype(int)) for c in kmeans.cluster_centers_]
    else:
        dominant_colors = [(128, 128, 128)]
    
    return ImageStats(
        width=w,
        height=h,
        has_alpha=has_alpha,
        unique_colors=unique_colors,
        is_grayscale=is_grayscale,
        is_binary=is_binary,
        gradient_likelihood=gradient_likelihood,
        edge_softness=edge_softness,
        dominant_colors=dominant_colors
    )


class BackendRouter:
    """
    Routes images to appropriate vectorization backend based on characteristics.
    """
    
    # Thresholds for routing decisions
    COLOR_THRESHOLD_BW = 2
    COLOR_THRESHOLD_FLAT = 24
    COLOR_THRESHOLD_COMPLEX = 64
    GRADIENT_THRESHOLD = 0.4
    EDGE_SOFTNESS_THRESHOLD = 0.5
    
    def __init__(self):
        pass
    
    def select_backend(self, stats: ImageStats) -> Tuple[BackendType, str, Dict]:
        """
        Select the most appropriate backend based on image statistics.
        
        Args:
            stats: ImageStats from analyze_image()
            
        Returns:
            Tuple of (BackendType, reason string, suggested params dict)
        """
        # Decision tree
        
        # 1. Binary/Monochrome images -> Potrace
        if stats.is_binary or stats.unique_colors <= self.COLOR_THRESHOLD_BW:
            return (
                BackendType.POTRACE,
                "Binary/monochrome image - using Potrace for clean contours",
                {"preset": "default", "auto_threshold": True}
            )
        
        # 2. Grayscale with few levels -> Potrace
        if stats.is_grayscale and stats.unique_colors <= 8:
            return (
                BackendType.POTRACE,
                "Grayscale with limited palette - using Potrace",
                {"preset": "smooth"}
            )
        
        # 3. Flat color icons (low color count, sharp edges) -> VTracer poster
        if stats.unique_colors <= self.COLOR_THRESHOLD_FLAT:
            if stats.edge_softness < self.EDGE_SOFTNESS_THRESHOLD:
                return (
                    BackendType.VTRACER,
                    "Flat color icon with sharp edges - using VTracer poster preset",
                    {"preset": "poster"}
                )
            else:
                return (
                    BackendType.VTRACER,
                    "Flat color icon with soft edges - using VTracer smooth preset",
                    {"preset": "smooth"}
                )
        
        # 4. Complex/photo images -> VTracer photo mode
        if stats.gradient_likelihood > self.GRADIENT_THRESHOLD or \
           stats.unique_colors > self.COLOR_THRESHOLD_COMPLEX:
            return (
                BackendType.VTRACER_PHOTO,
                "Complex image with gradients - using VTracer photo preset",
                {"preset": "photo"}
            )
        
        # 5. Default: Medium complexity -> VTracer default
        return (
            BackendType.VTRACER,
            "Standard complexity - using VTracer default preset",
            {"preset": "default"}
        )
    
    def get_fallback_order(self, primary: BackendType) -> List[BackendType]:
        """
        Get fallback order if primary backend fails.
        
        Args:
            primary: Initially selected backend
            
        Returns:
            List of backends to try in order
        """
        orders = {
            BackendType.POTRACE: [BackendType.POTRACE, BackendType.VTRACER],
            BackendType.VTRACER: [BackendType.VTRACER, BackendType.VTRACER_PHOTO],
            BackendType.VTRACER_PHOTO: [BackendType.VTRACER_PHOTO, BackendType.VTRACER],
        }
        return orders.get(primary, [BackendType.VTRACER])
    
    def analyze_and_route(self, image: np.ndarray) -> Tuple[BackendType, str, Dict, ImageStats]:
        """
        Convenience method to analyze image and select backend in one call.
        
        Args:
            image: Input image (BGR or BGRA)
            
        Returns:
            Tuple of (BackendType, reason, params, ImageStats)
        """
        stats = analyze_image(image)
        backend, reason, params = self.select_backend(stats)
        return backend, reason, params, stats


def route_image(image: np.ndarray) -> Tuple[str, Dict]:
    """
    Simple helper to route an image to appropriate backend.
    
    Args:
        image: Input image
        
    Returns:
        Tuple of (backend name string, suggested params)
    """
    router = BackendRouter()
    backend, reason, params, _ = router.analyze_and_route(image)
    print(f"Routing decision: {reason}")
    return backend.value, params
