"""
Retry Agent for handling failed vectorization attempts.
Implements deterministic retry strategies with parameter adjustments.
"""

from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from ..vectorization.router import BackendType
from ..quality.qa_gate import QAResult


class RetryStrategy(Enum):
    """Available retry strategies."""
    ADJUST_PREPROCESSING = "adjust_preprocessing"
    WIDEN_PARAMETERS = "widen_parameters"
    SWITCH_BACKEND = "switch_backend"
    INCREASE_QUALITY = "increase_quality"


@dataclass
class RetryPlan:
    """Plan for retry attempt."""
    strategy: RetryStrategy
    preprocessing_adjustments: Dict
    backend: BackendType
    params: Dict
    reason: str


class RetryAgent:
    """
    Manages retry logic for failed vectorization attempts.
    Applies deterministic strategies to improve results.
    """
    
    MAX_RETRIES = 3
    
    def __init__(self):
        self.attempt_history = []
    
    def analyze_failure(self, qa_result: QAResult) -> List[str]:
        """
        Analyze QA result to determine failure reasons.
        
        Args:
            qa_result: Result from quality gate
            
        Returns:
            List of identified issues
        """
        issues = []
        
        # Check violations for specific issues
        for violation in qa_result.violations:
            viol_lower = violation.lower()
            
            if "similarity" in viol_lower:
                issues.append("low_similarity")
            elif "seam" in viol_lower:
                issues.append("seams_detected")
            elif "paths" in viol_lower or "nodes" in viol_lower:
                issues.append("too_complex")
            elif "file" in viol_lower and "large" in viol_lower:
                issues.append("file_too_large")
        
        # Check scores
        if qa_result.similarity_scores.get("edge_similarity", 1.0) < 0.8:
            issues.append("edge_mismatch")
        
        if qa_result.similarity_scores.get("pixel_similarity", 1.0) < 0.7:
            issues.append("color_mismatch")
        
        return list(set(issues))  # Dedupe
    
    def plan_retry(
        self,
        qa_result: QAResult,
        current_backend: BackendType,
        current_params: Dict,
        attempt_number: int
    ) -> Optional[RetryPlan]:
        """
        Create a retry plan based on failure analysis.
        
        Args:
            qa_result: Failed QA result
            current_backend: Backend that was used
            current_params: Parameters that were used
            attempt_number: Current attempt number (0-indexed)
            
        Returns:
            RetryPlan or None if max retries exceeded
        """
        if attempt_number >= self.MAX_RETRIES:
            return None
        
        issues = self.analyze_failure(qa_result)
        
        # Strategy selection based on issues and attempt number
        
        # Attempt 1: Try adjusting preprocessing
        if attempt_number == 0:
            preprocessing_adj = {}
            
            if "low_similarity" in issues or "edge_mismatch" in issues:
                preprocessing_adj["sharpen_strength"] = 0.8
                preprocessing_adj["denoise_strength"] = 5
            
            if "color_mismatch" in issues:
                preprocessing_adj["n_colors"] = max(4, current_params.get("n_colors", 16) - 4)
            
            return RetryPlan(
                strategy=RetryStrategy.ADJUST_PREPROCESSING,
                preprocessing_adjustments=preprocessing_adj,
                backend=current_backend,
                params=current_params,
                reason="Adjusting preprocessing based on QA feedback"
            )
        
        # Attempt 2: Widen vectorization parameters
        if attempt_number == 1:
            new_params = dict(current_params)
            
            if "too_complex" in issues or "file_too_large" in issues:
                # Simplify output
                new_params["filter_speckle"] = min(16, current_params.get("filter_speckle", 4) + 4)
                new_params["path_precision"] = max(2, current_params.get("path_precision", 4) - 1)
            
            if "seams_detected" in issues:
                new_params["hierarchical"] = "stacked"
            
            if "edge_mismatch" in issues:
                new_params["corner_threshold"] = current_params.get("corner_threshold", 45) - 10
            
            return RetryPlan(
                strategy=RetryStrategy.WIDEN_PARAMETERS,
                preprocessing_adjustments={},
                backend=current_backend,
                params=new_params,
                reason="Widening vectorization parameters"
            )
        
        # Attempt 3: Switch backend
        if attempt_number == 2:
            # Try alternative backend
            if current_backend == BackendType.VTRACER:
                new_backend = BackendType.POTRACE
                new_params = {"preset": "smooth", "auto_threshold": True}
            elif current_backend == BackendType.POTRACE:
                new_backend = BackendType.VTRACER
                new_params = {"preset": "photo"}
            else:
                new_backend = BackendType.VTRACER
                new_params = {"preset": "minimal"}
            
            return RetryPlan(
                strategy=RetryStrategy.SWITCH_BACKEND,
                preprocessing_adjustments={"n_colors": 8},  # More aggressive quantization
                backend=new_backend,
                params=new_params,
                reason="Switching to alternative backend"
            )
        
        return None
    
    def should_continue(
        self,
        qa_result: QAResult,
        attempt_number: int
    ) -> bool:
        """
        Determine if retrying is worthwhile.
        
        Args:
            qa_result: Current QA result
            attempt_number: Current attempt
            
        Returns:
            True if retry might help
        """
        if attempt_number >= self.MAX_RETRIES:
            return False
        
        # If score is already decent, don't retry
        if qa_result.overall_score >= 0.6:
            return False
        
        # If completely failed, probably won't help
        if qa_result.overall_score < 0.1:
            return False
        
        return True
    
    def record_attempt(
        self,
        attempt: int,
        backend: BackendType,
        params: Dict,
        qa_result: QAResult
    ):
        """Record attempt for history tracking."""
        self.attempt_history.append({
            "attempt": attempt,
            "backend": backend.value,
            "params": params,
            "score": qa_result.overall_score,
            "passed": qa_result.passed
        })
    
    def get_best_attempt(self) -> Optional[Dict]:
        """Get the best attempt from history."""
        if not self.attempt_history:
            return None
        
        return max(self.attempt_history, key=lambda x: x["score"])
    
    def reset(self):
        """Reset attempt history."""
        self.attempt_history = []
