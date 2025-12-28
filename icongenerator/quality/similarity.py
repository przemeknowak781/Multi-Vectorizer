"""
Similarity scoring utilities for comparing rasterized SVG against reference images.
Uses pixel-by-pixel comparison and edge detection for contour matching.
"""

import cv2
import numpy as np
from typing import Tuple, Dict


def calculate_pixel_diff(img1: np.ndarray, img2: np.ndarray) -> float:
    """
    Calculate normalized pixel difference between two images.
    
    Args:
        img1: First image (BGR or grayscale)
        img2: Second image (BGR or grayscale)
        
    Returns:
        Similarity score 0.0-1.0 (1.0 = identical)
    """
    # Ensure same size
    if img1.shape[:2] != img2.shape[:2]:
        img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]), interpolation=cv2.INTER_AREA)
    
    # Convert to grayscale if needed
    if len(img1.shape) == 3:
        img1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    if len(img2.shape) == 3:
        img2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)
    
    # Calculate absolute difference
    diff = cv2.absdiff(img1, img2)
    
    # Normalize: 0 = completely different, 1 = identical
    max_possible_diff = 255 * img1.size
    actual_diff = np.sum(diff)
    
    similarity = 1.0 - (actual_diff / max_possible_diff)
    return float(similarity)


def calculate_edge_diff(img1: np.ndarray, img2: np.ndarray) -> float:
    """
    Calculate edge-map difference using Sobel operator.
    Better for contour matching than pure pixel diff.
    
    Args:
        img1: First image
        img2: Second image
        
    Returns:
        Similarity score 0.0-1.0 (1.0 = identical edges)
    """
    # Ensure same size
    if img1.shape[:2] != img2.shape[:2]:
        img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]), interpolation=cv2.INTER_AREA)
    
    # Convert to grayscale
    if len(img1.shape) == 3:
        img1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    if len(img2.shape) == 3:
        img2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)
    
    # Apply Sobel edge detection
    edges1_x = cv2.Sobel(img1, cv2.CV_64F, 1, 0, ksize=3)
    edges1_y = cv2.Sobel(img1, cv2.CV_64F, 0, 1, ksize=3)
    edges1 = np.sqrt(edges1_x**2 + edges1_y**2)
    
    edges2_x = cv2.Sobel(img2, cv2.CV_64F, 1, 0, ksize=3)
    edges2_y = cv2.Sobel(img2, cv2.CV_64F, 0, 1, ksize=3)
    edges2 = np.sqrt(edges2_x**2 + edges2_y**2)
    
    # Normalize edge maps
    edges1 = cv2.normalize(edges1, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    edges2 = cv2.normalize(edges2, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    
    # Calculate difference
    diff = cv2.absdiff(edges1, edges2)
    max_diff = 255 * edges1.size
    actual_diff = np.sum(diff)
    
    similarity = 1.0 - (actual_diff / max_diff)
    return float(similarity)


def calculate_ssim_like(img1: np.ndarray, img2: np.ndarray) -> float:
    """
    Simplified SSIM-like structural similarity metric.
    Considers luminance, contrast, and structure.
    
    Args:
        img1: First image
        img2: Second image
        
    Returns:
        Similarity score 0.0-1.0
    """
    # Ensure same size
    if img1.shape[:2] != img2.shape[:2]:
        img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]), interpolation=cv2.INTER_AREA)
    
    # Convert to grayscale
    if len(img1.shape) == 3:
        img1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    if len(img2.shape) == 3:
        img2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)
    
    img1 = img1.astype(np.float64)
    img2 = img2.astype(np.float64)
    
    # Constants for stability
    C1 = (0.01 * 255) ** 2
    C2 = (0.03 * 255) ** 2
    
    # Mean
    mu1 = cv2.GaussianBlur(img1, (11, 11), 1.5)
    mu2 = cv2.GaussianBlur(img2, (11, 11), 1.5)
    
    mu1_sq = mu1 ** 2
    mu2_sq = mu2 ** 2
    mu1_mu2 = mu1 * mu2
    
    # Variance
    sigma1_sq = cv2.GaussianBlur(img1 ** 2, (11, 11), 1.5) - mu1_sq
    sigma2_sq = cv2.GaussianBlur(img2 ** 2, (11, 11), 1.5) - mu2_sq
    sigma12 = cv2.GaussianBlur(img1 * img2, (11, 11), 1.5) - mu1_mu2
    
    # SSIM formula
    ssim_map = ((2 * mu1_mu2 + C1) * (2 * sigma12 + C2)) / \
               ((mu1_sq + mu2_sq + C1) * (sigma1_sq + sigma2_sq + C2))
    
    return float(np.mean(ssim_map))


def calculate_combined_similarity(
    img1: np.ndarray, 
    img2: np.ndarray,
    pixel_weight: float = 0.3,
    edge_weight: float = 0.4,
    ssim_weight: float = 0.3
) -> Dict[str, float]:
    """
    Calculate combined similarity score using multiple metrics.
    
    Args:
        img1: Reference image
        img2: Comparison image
        pixel_weight: Weight for pixel diff (default 0.3)
        edge_weight: Weight for edge diff (default 0.4)
        ssim_weight: Weight for SSIM (default 0.3)
        
    Returns:
        Dictionary with individual and combined scores
    """
    pixel_score = calculate_pixel_diff(img1, img2)
    edge_score = calculate_edge_diff(img1, img2)
    ssim_score = calculate_ssim_like(img1, img2)
    
    combined = (
        pixel_weight * pixel_score +
        edge_weight * edge_score +
        ssim_weight * ssim_score
    )
    
    return {
        "pixel_similarity": pixel_score,
        "edge_similarity": edge_score,
        "ssim_similarity": ssim_score,
        "combined_score": combined
    }


def detect_seams(svg_rasterized: np.ndarray, background_color: Tuple[int, int, int] = (255, 255, 255)) -> float:
    """
    Detect thin seams/gaps between shapes where background shows through.
    
    Args:
        svg_rasterized: Rasterized SVG image (BGR)
        background_color: Expected background color (default white)
        
    Returns:
        Seam score 0.0-1.0 (1.0 = no seams detected, 0.0 = many seams)
    """
    # Create mask for background color
    bg = np.array(background_color, dtype=np.uint8)
    
    # Find pixels matching background
    bg_mask = np.all(svg_rasterized == bg, axis=2).astype(np.uint8)
    
    # Apply morphological opening to find isolated thin background lines
    kernel = np.ones((3, 3), np.uint8)
    opened = cv2.morphologyEx(bg_mask, cv2.MORPH_OPEN, kernel)
    
    # The difference shows thin seams
    seams = bg_mask - opened
    
    # Calculate seam ratio
    total_bg_pixels = np.sum(bg_mask)
    seam_pixels = np.sum(seams)
    
    if total_bg_pixels == 0:
        return 1.0  # No background, no seams
    
    seam_ratio = seam_pixels / total_bg_pixels
    
    # Invert: higher = better (fewer seams)
    return float(max(0.0, 1.0 - seam_ratio * 10))  # Scale for sensitivity
