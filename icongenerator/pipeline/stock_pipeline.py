"""
Stock Quality Pipeline Orchestrator.
Main entry point for producing stock-quality SVG icons from raster images.
"""

import os
import shutil
import tempfile
from typing import Optional, Tuple, List, Dict
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from ..preprocessing.enhanced_filters import EnhancedPreprocessor, preprocess_for_vectorization
from ..preprocessing.quantizer import ColorQuantizer
from ..vectorization.router import BackendRouter, BackendType, analyze_image
from ..vectorization.vtracer_wrapper import VTracerWrapper, VTracerParams, VTRACER_PRESETS
from ..vectorization.potrace_wrapper import PotraceWrapper
from ..quality.qa_gate import QualityGate, QAResult
from ..quality.complexity import analyze_svg_file
from .candidate_generator import CandidateGenerator, CandidateInfo
from .retry_agent import RetryAgent


@dataclass
class PipelineResult:
    """Result from stock quality pipeline."""
    success: bool
    svg_path: Optional[str]
    qa_result: Optional[QAResult]
    best_params: Dict
    backend_used: str
    all_candidates: List[CandidateInfo]
    processing_info: Dict


class StockQualityPipeline:
    """
    Complete pipeline for generating stock-quality SVG icons.
    
    Pipeline stages:
    1. Preprocessing (denoise, upscale, quantize)
    2. Backend routing (select best vectorizer)
    3. Candidate generation (parameter sweeps)
    4. Quality evaluation (compare to reference)
    5. Best candidate selection
    6. Optional retry with adjusted params
    """
    
    def __init__(
        self,
        output_dir: str = "output",
        temp_dir: str = None,
        min_quality_score: float = 0.75,
        max_candidates: int = 15,
        mode: str = "stock"
    ):
        """
        Initialize stock quality pipeline.
        
        Args:
            output_dir: Directory for final outputs
            temp_dir: Directory for temporary files
            min_quality_score: Minimum QA score to accept (0.0-1.0)
            max_candidates: Maximum candidates to generate
            mode: 'stock' (thorough), 'quick', or 'minimal'
        """
        self.output_dir = output_dir
        self.temp_dir = temp_dir or tempfile.mkdtemp(prefix="icon_pipeline_")
        self.min_quality_score = min_quality_score
        self.max_candidates = max_candidates
        self.mode = mode
        
        # Initialize components
        self.preprocessor = EnhancedPreprocessor(
            denoise_strength=10,
            sharpen_strength=0.5,
            morphological_cleanup=True,
            auto_levels=True,
            target_upscale_size=1024
        )
        self.quantizer = ColorQuantizer()
        self.router = BackendRouter()
        self.quality_gate = QualityGate()
        self.retry_agent = RetryAgent()
        
        # Create directories
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(self.temp_dir, exist_ok=True)
    
    def _load_image(self, image_source) -> Tuple[np.ndarray, str]:
        """
        Load image from various sources.
        
        Args:
            image_source: Path string, numpy array, or PIL Image
            
        Returns:
            Tuple of (numpy array BGR, temp path if created)
        """
        temp_path = None
        
        if isinstance(image_source, str):
            # File path
            image = cv2.imread(image_source, cv2.IMREAD_UNCHANGED)
            if image is None:
                raise ValueError(f"Could not load image: {image_source}")
        
        elif isinstance(image_source, np.ndarray):
            image = image_source
        
        elif isinstance(image_source, Image.Image):
            # Convert PIL to numpy
            image = np.array(image_source)
            if len(image.shape) == 3:
                if image.shape[2] == 4:
                    image = cv2.cvtColor(image, cv2.COLOR_RGBA2BGRA)
                else:
                    image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        
        else:
            raise ValueError(f"Unsupported image source type: {type(image_source)}")
        
        return image, temp_path
    
    def _save_temp_image(self, image: np.ndarray, name: str) -> str:
        """Save image to temp directory and return path."""
        path = os.path.join(self.temp_dir, f"{name}.png")
        cv2.imwrite(path, image)
        return path
    
    def process(
        self,
        image_source,
        output_name: str = "output",
        n_colors: int = None,
        skip_preprocessing: bool = False,
        verbose: bool = True
    ) -> PipelineResult:
        """
        Process image through complete stock quality pipeline.
        
        Args:
            image_source: Input image (path, numpy array, or PIL Image)
            output_name: Base name for output file (without extension)
            n_colors: Override color count for quantization (None = auto)
            skip_preprocessing: Skip preprocessing step
            verbose: Print progress information
            
        Returns:
            PipelineResult with success status, SVG path, and details
        """
        processing_info = {
            "stages": [],
            "timings": {}
        }
        
        try:
            # 1. Load image
            if verbose:
                print("Stage 1: Loading image...")
            
            image, _ = self._load_image(image_source)
            original_shape = image.shape[:2]
            processing_info["original_size"] = original_shape
            processing_info["stages"].append("load")
            
            # 2. Preprocessing
            if not skip_preprocessing:
                if verbose:
                    print("Stage 2: Preprocessing...")
                
                processed, preprocess_info = self.preprocessor.process(image)
                processing_info["preprocessing"] = preprocess_info
                processing_info["stages"].append("preprocess")
            else:
                processed = image
            
            # 3. Color quantization (if requested or auto)
            if n_colors is not None or not skip_preprocessing:
                if verbose:
                    print("Stage 3: Color quantization...")
                
                target_colors = n_colors if n_colors else None
                quantized = self.quantizer.quantize(processed, n_colors=target_colors)
                processing_info["quantized_colors"] = target_colors or "auto"
                processing_info["stages"].append("quantize")
            else:
                quantized = processed
            
            # Save preprocessed image for vectorization
            preprocessed_path = self._save_temp_image(quantized, "preprocessed")
            
            # 4. Backend routing
            if verbose:
                print("Stage 4: Analyzing image and selecting backend...")
            
            backend, reason, suggested_params, stats = self.router.analyze_and_route(quantized)
            processing_info["backend_routing"] = {
                "selected": backend.value,
                "reason": reason,
                "image_stats": {
                    "unique_colors": stats.unique_colors,
                    "is_grayscale": stats.is_grayscale,
                    "is_binary": stats.is_binary,
                    "gradient_likelihood": stats.gradient_likelihood,
                    "edge_softness": stats.edge_softness
                }
            }
            processing_info["stages"].append("route")
            
            if verbose:
                print(f"   -> {reason}")
            
            # 5. Generate candidates
            if verbose:
                print("Stage 5: Generating vectorization candidates...")
            
            generator = CandidateGenerator(
                output_dir=os.path.join(self.temp_dir, "candidates"),
                max_candidates=self.max_candidates
            )
            
            candidates = generator.generate_all_candidates(
                image_path=preprocessed_path,
                image_array=quantized,
                primary_backend=backend,
                mode=self.mode
            )
            
            processing_info["candidates_generated"] = len(candidates)
            processing_info["stages"].append("generate")
            
            if verbose:
                print(f"   -> Generated {len(candidates)} candidates")
            
            if not candidates:
                return PipelineResult(
                    success=False,
                    svg_path=None,
                    qa_result=None,
                    best_params={},
                    backend_used="none",
                    all_candidates=[],
                    processing_info=processing_info
                )
            
            # 6. Quality evaluation
            if verbose:
                print("Stage 6: Evaluating candidates...")
            
            # Use preprocessed image as reference for comparison
            reference = quantized
            
            best_candidate = None
            best_score = 0.0
            best_result = None
            
            for i, candidate in enumerate(candidates):
                result = self.quality_gate.evaluate(
                    candidate.path,
                    reference,
                    verbose=False
                )
                
                if result.overall_score > best_score:
                    best_score = result.overall_score
                    best_candidate = candidate
                    best_result = result
                
                if verbose and i < 5:  # Show first 5
                    print(f"   [{candidate.backend}] {candidate.param_hash}: {result.overall_score:.3f}")
            
            processing_info["best_score"] = best_score
            processing_info["stages"].append("evaluate")
            
            if verbose:
                print(f"   -> Best score: {best_score:.3f}")
            
            # 7. Check if quality is acceptable
            if best_score < self.min_quality_score:
                if verbose:
                    print(f"Stage 7: Score below threshold ({self.min_quality_score}), attempting retry...")
                
                # Try retry strategies
                self.retry_agent.reset()
                retry_success = False
                
                for attempt in range(self.retry_agent.MAX_RETRIES):
                    if not self.retry_agent.should_continue(best_result, attempt):
                        break
                    
                    plan = self.retry_agent.plan_retry(
                        best_result,
                        backend,
                        best_candidate.params,
                        attempt
                    )
                    
                    if plan is None:
                        break
                    
                    if verbose:
                        print(f"   Retry {attempt + 1}: {plan.reason}")
                    
                    # Apply preprocessing adjustments if any
                    if plan.preprocessing_adjustments:
                        adj = plan.preprocessing_adjustments
                        retry_processed, _ = EnhancedPreprocessor(
                            denoise_strength=adj.get("denoise_strength", 10),
                            sharpen_strength=adj.get("sharpen_strength", 0.5),
                            target_upscale_size=1024
                        ).process(image)
                        
                        if "n_colors" in adj:
                            retry_processed = self.quantizer.quantize(
                                retry_processed, 
                                n_colors=adj["n_colors"]
                            )
                        
                        retry_path = self._save_temp_image(retry_processed, f"retry_{attempt}")
                    else:
                        retry_path = preprocessed_path
                        retry_processed = quantized
                    
                    # Generate new candidate with retry params
                    retry_output = os.path.join(self.temp_dir, f"retry_{attempt}.svg")
                    
                    if plan.backend == BackendType.VTRACER:
                        params = VTracerParams(**{
                            **VTRACER_PRESETS.get(plan.params.get("preset", "default"), VTRACER_PRESETS["default"]).__dict__,
                            **{k: v for k, v in plan.params.items() if k != "preset"}
                        })
                        VTracerWrapper().convert(retry_path, retry_output, params)
                    else:
                        PotraceWrapper().convert(retry_processed, retry_output)
                    
                    if os.path.exists(retry_output):
                        retry_result = self.quality_gate.evaluate(
                            retry_output,
                            retry_processed,
                            verbose=False
                        )
                        
                        self.retry_agent.record_attempt(
                            attempt, plan.backend, plan.params, retry_result
                        )
                        
                        if retry_result.overall_score > best_score:
                            best_score = retry_result.overall_score
                            best_candidate = CandidateInfo(
                                path=retry_output,
                                backend=plan.backend.value,
                                params=plan.params,
                                param_hash=f"retry_{attempt}"
                            )
                            best_result = retry_result
                            
                            if best_score >= self.min_quality_score:
                                retry_success = True
                                break
                
                processing_info["stages"].append("retry")
                processing_info["retry_attempts"] = len(self.retry_agent.attempt_history)
            
            # 8. Copy best result to output directory
            if verbose:
                print("Stage 8: Finalizing output...")
            
            output_path = os.path.join(self.output_dir, f"{output_name}.svg")
            shutil.copy2(best_candidate.path, output_path)
            
            processing_info["stages"].append("export")
            
            # Final result
            success = best_score >= self.min_quality_score
            
            if verbose:
                status = "✓ SUCCESS" if success else "⚠ BELOW THRESHOLD"
                print(f"\n{status}: Final score {best_score:.3f}")
                print(f"Output: {output_path}")
            
            return PipelineResult(
                success=success,
                svg_path=output_path,
                qa_result=best_result,
                best_params=best_candidate.params,
                backend_used=best_candidate.backend,
                all_candidates=candidates,
                processing_info=processing_info
            )
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            
            return PipelineResult(
                success=False,
                svg_path=None,
                qa_result=None,
                best_params={},
                backend_used="error",
                all_candidates=[],
                processing_info={"error": str(e)}
            )
    
    def cleanup(self):
        """Remove temporary files."""
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)


def process_image_to_stock_svg(
    image_path: str,
    output_path: str = None,
    mode: str = "stock",
    verbose: bool = True
) -> Tuple[bool, Optional[str], Dict]:
    """
    Convenience function to process a single image.
    
    Args:
        image_path: Path to input image
        output_path: Path for output SVG (optional)
        mode: 'stock', 'quick', or 'minimal'
        verbose: Print progress
        
    Returns:
        Tuple of (success, svg_path, info_dict)
    """
    output_dir = os.path.dirname(output_path) if output_path else "output"
    output_name = Path(output_path).stem if output_path else Path(image_path).stem
    
    pipeline = StockQualityPipeline(
        output_dir=output_dir,
        mode=mode
    )
    
    try:
        result = pipeline.process(
            image_path,
            output_name=output_name,
            verbose=verbose
        )
        
        return result.success, result.svg_path, result.processing_info
    finally:
        pipeline.cleanup()
