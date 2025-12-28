"""
Quality Gate for SVG evaluation.
Main orchestrator for quality checks - combines similarity, complexity, and seam detection.
"""

import os
import tempfile
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass

import cv2
import numpy as np

try:
    import cairosvg
    HAS_CAIROSVG = True
except ImportError:
    HAS_CAIROSVG = False

from .similarity import calculate_combined_similarity, detect_seams
from .complexity import analyze_svg_file, ComplexityLimits


@dataclass
class QAResult:
    """Result of quality gate evaluation."""
    passed: bool
    overall_score: float  # 0.0 - 1.0
    similarity_scores: Dict[str, float]
    complexity_analysis: Dict
    seam_score: float
    violations: List[str]
    recommendations: List[str]


class QualityGate:
    """
    Quality Gate for evaluating SVG outputs against reference images.
    
    Evaluation criteria:
    1. Visual similarity to reference (pixel, edge, structural)
    2. SVG complexity (paths, nodes, file size)
    3. Seam/gap detection
    4. Configurable thresholds for pass/fail
    """
    
    # Default thresholds
    MIN_SIMILARITY_SCORE = 0.85  # Combined similarity must be >= this
    MIN_SEAM_SCORE = 0.9  # Seam score must be >= this
    RASTER_SIZES = [32, 64, 256]  # Sizes to test at
    
    def __init__(
        self,
        min_similarity: float = None,
        min_seam_score: float = None,
        raster_sizes: List[int] = None,
        complexity_limits: ComplexityLimits = None
    ):
        """
        Initialize Quality Gate with optional custom thresholds.
        """
        self.min_similarity = min_similarity or self.MIN_SIMILARITY_SCORE
        self.min_seam_score = min_seam_score or self.MIN_SEAM_SCORE
        self.raster_sizes = raster_sizes or self.RASTER_SIZES
        self.complexity_limits = complexity_limits or ComplexityLimits()
    
    def rasterize_svg(self, svg_path: str, size: int) -> Optional[np.ndarray]:
        """
        Rasterize SVG to PNG at specified size.
        
        Args:
            svg_path: Path to SVG file
            size: Target size (square)
            
        Returns:
            NumPy array (BGR) or None if failed
        """
        if not HAS_CAIROSVG:
            print("Warning: cairosvg not available, skipping rasterization")
            return None
        
        try:
            # Render to temp PNG
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
            
            cairosvg.svg2png(
                url=svg_path,
                write_to=tmp_path,
                output_width=size,
                output_height=size
            )
            
            # Read with OpenCV
            img = cv2.imread(tmp_path, cv2.IMREAD_COLOR)
            
            # Cleanup
            os.unlink(tmp_path)
            
            return img
            
        except Exception as e:
            print(f"Rasterization failed: {e}")
            return None
    
    def rasterize_svg_string(self, svg_content: str, size: int) -> Optional[np.ndarray]:
        """
        Rasterize SVG from string content.
        """
        if not HAS_CAIROSVG:
            return None
        
        try:
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
            
            cairosvg.svg2png(
                bytestring=svg_content.encode('utf-8'),
                write_to=tmp_path,
                output_width=size,
                output_height=size
            )
            
            img = cv2.imread(tmp_path, cv2.IMREAD_COLOR)
            os.unlink(tmp_path)
            
            return img
            
        except Exception as e:
            print(f"Rasterization from string failed: {e}")
            return None
    
    def evaluate(
        self,
        svg_path: str,
        reference_image: np.ndarray,
        verbose: bool = False
    ) -> QAResult:
        """
        Evaluate SVG quality against reference image.
        
        Args:
            svg_path: Path to SVG file to evaluate
            reference_image: Original reference image (BGR numpy array)
            verbose: Print detailed output
            
        Returns:
            QAResult with scores and pass/fail status
        """
        violations = []
        recommendations = []
        
        # 1. Complexity Analysis
        if verbose:
            print("Analyzing SVG complexity...")
        
        complexity = analyze_svg_file(svg_path)
        
        if not complexity.get("valid", False):
            return QAResult(
                passed=False,
                overall_score=0.0,
                similarity_scores={},
                complexity_analysis=complexity,
                seam_score=0.0,
                violations=[complexity.get("error", "Invalid SVG")],
                recommendations=["Fix SVG syntax errors"]
            )
        
        # Check complexity limits
        complexity_passed, complexity_violations = ComplexityLimits.check_limits(complexity)
        violations.extend(complexity_violations)
        
        if complexity["path_count"] > 100:
            recommendations.append(f"Consider reducing path count ({complexity['path_count']} paths)")
        
        # 2. Similarity Analysis
        if verbose:
            print("Calculating similarity scores...")
        
        similarity_scores_all = []
        best_similarity = {}
        
        for size in self.raster_sizes:
            # Rasterize SVG
            svg_raster = self.rasterize_svg(svg_path, size)
            
            if svg_raster is None:
                continue
            
            # Resize reference to match
            ref_resized = cv2.resize(reference_image, (size, size), interpolation=cv2.INTER_AREA)
            
            # Calculate similarity
            scores = calculate_combined_similarity(ref_resized, svg_raster)
            similarity_scores_all.append(scores)
            
            if verbose:
                print(f"  Size {size}px: Combined={scores['combined_score']:.3f}")
        
        # Average across sizes
        if similarity_scores_all:
            best_similarity = {
                "pixel_similarity": np.mean([s["pixel_similarity"] for s in similarity_scores_all]),
                "edge_similarity": np.mean([s["edge_similarity"] for s in similarity_scores_all]),
                "ssim_similarity": np.mean([s["ssim_similarity"] for s in similarity_scores_all]),
                "combined_score": np.mean([s["combined_score"] for s in similarity_scores_all])
            }
        else:
            best_similarity = {
                "pixel_similarity": 0.0,
                "edge_similarity": 0.0,
                "ssim_similarity": 0.0,
                "combined_score": 0.0
            }
            violations.append("Could not rasterize SVG for comparison")
        
        # Check similarity threshold
        if best_similarity["combined_score"] < self.min_similarity:
            violations.append(
                f"Similarity too low: {best_similarity['combined_score']:.3f} < {self.min_similarity}"
            )
            recommendations.append("Try adjusting preprocessing or vectorization parameters")
        
        # 3. Seam Detection
        if verbose:
            print("Checking for seams...")
        
        seam_score = 1.0  # Default perfect if can't check
        
        # Use largest size for seam detection
        svg_raster_large = self.rasterize_svg(svg_path, 512)
        if svg_raster_large is not None:
            seam_score = detect_seams(svg_raster_large)
            
            if seam_score < self.min_seam_score:
                violations.append(f"Seams detected: score {seam_score:.3f} < {self.min_seam_score}")
                recommendations.append("Use 'hierarchical=stacked' in VTracer or Vectorizer.AI gap filler")
        
        # 4. Calculate Overall Score
        # Weights: similarity 50%, complexity 30%, seams 20%
        complexity_score_normalized = max(0, 1 - (complexity["complexity_score"] / 1000))
        
        overall_score = (
            0.50 * best_similarity.get("combined_score", 0) +
            0.30 * complexity_score_normalized +
            0.20 * seam_score
        )
        
        # 5. Determine Pass/Fail
        passed = len(violations) == 0 and overall_score >= 0.75
        
        if verbose:
            print(f"\nOverall Score: {overall_score:.3f}")
            print(f"Passed: {passed}")
            if violations:
                print(f"Violations: {violations}")
        
        return QAResult(
            passed=passed,
            overall_score=overall_score,
            similarity_scores=best_similarity,
            complexity_analysis=complexity,
            seam_score=seam_score,
            violations=violations,
            recommendations=recommendations
        )
    
    def evaluate_candidates(
        self,
        svg_paths: List[str],
        reference_image: np.ndarray,
        return_best: bool = True
    ) -> Tuple[Optional[str], List[QAResult]]:
        """
        Evaluate multiple SVG candidates and optionally return the best one.
        
        Args:
            svg_paths: List of SVG file paths
            reference_image: Reference image for comparison
            return_best: If True, return path to best candidate
            
        Returns:
            Tuple of (best_svg_path or None, list of QAResults)
        """
        results = []
        
        for svg_path in svg_paths:
            result = self.evaluate(svg_path, reference_image, verbose=False)
            results.append((svg_path, result))
        
        if not results:
            return None, []
        
        # Sort by overall score (descending)
        results.sort(key=lambda x: x[1].overall_score, reverse=True)
        
        best_path = results[0][0] if return_best else None
        
        return best_path, [r[1] for r in results]


def quick_evaluate(svg_path: str, reference_path: str) -> QAResult:
    """
    Quick evaluation helper function.
    
    Args:
        svg_path: Path to SVG file
        reference_path: Path to reference image (PNG/JPG)
        
    Returns:
        QAResult
    """
    reference = cv2.imread(reference_path, cv2.IMREAD_COLOR)
    if reference is None:
        raise ValueError(f"Could not load reference image: {reference_path}")
    
    gate = QualityGate()
    return gate.evaluate(svg_path, reference, verbose=True)
