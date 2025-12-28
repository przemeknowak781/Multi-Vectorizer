"""
Candidate Generator for parameter sweep vectorization.
Generates multiple SVG candidates with different parameter combinations.
"""

import os
import tempfile
import itertools
from typing import List, Dict, Generator, Optional, Tuple
from dataclasses import dataclass

import cv2
import numpy as np

from ..vectorization.vtracer_wrapper import VTracerWrapper, VTracerParams, VTRACER_PRESETS
from ..vectorization.potrace_wrapper import PotraceWrapper, PotraceParams, POTRACE_PRESETS
from ..vectorization.router import BackendType


@dataclass
class CandidateInfo:
    """Information about a generated candidate."""
    path: str
    backend: str
    params: Dict
    param_hash: str


# Default sweep configurations
VTRACER_SWEEP_STOCK = {
    "corner_threshold": [25, 40, 55],
    "filter_speckle": [2, 4, 8],
    "path_precision": [3, 4],
}

VTRACER_SWEEP_QUICK = {
    "corner_threshold": [30, 50],
    "filter_speckle": [4, 8],
}

POTRACE_SWEEP_STOCK = {
    "alpha_max": [0.6, 1.0, 1.33],
    "turd_size": [2, 5],
    "opt_tolerance": [0.2, 0.4],
}

POTRACE_SWEEP_QUICK = {
    "alpha_max": [0.8, 1.2],
    "turd_size": [3],
}


class CandidateGenerator:
    """
    Generates multiple vectorization candidates using parameter sweeps.
    """
    
    def __init__(
        self,
        output_dir: str = None,
        max_candidates: int = 20
    ):
        """
        Initialize candidate generator.
        
        Args:
            output_dir: Directory for temporary candidates (uses temp if None)
            max_candidates: Maximum candidates to generate per run
        """
        self.output_dir = output_dir or tempfile.mkdtemp(prefix="svg_candidates_")
        self.max_candidates = max_candidates
        
        self.vtracer = VTracerWrapper()
        self.potrace = PotraceWrapper()
        
        os.makedirs(self.output_dir, exist_ok=True)
    
    def _generate_param_hash(self, params: Dict) -> str:
        """Generate a short hash for parameter combination."""
        items = sorted(params.items())
        return "_".join(f"{k[:3]}{v}" for k, v in items)[:40]
    
    def generate_vtracer_candidates(
        self,
        image_path: str,
        sweep_config: Dict = None,
        presets: List[str] = None
    ) -> Generator[CandidateInfo, None, None]:
        """
        Generate VTracer candidates with parameter sweep.
        
        Args:
            image_path: Path to input image
            sweep_config: Parameter sweep configuration
            presets: List of preset names to include
            
        Yields:
            CandidateInfo for each generated candidate
        """
        candidate_count = 0
        
        # Generate from presets first
        if presets:
            for preset in presets:
                if candidate_count >= self.max_candidates:
                    return
                
                params = VTRACER_PRESETS.get(preset)
                if not params:
                    continue
                
                output_path = os.path.join(
                    self.output_dir, 
                    f"vt_preset_{preset}.svg"
                )
                
                if self.vtracer.convert(image_path, output_path, params):
                    candidate_count += 1
                    yield CandidateInfo(
                        path=output_path,
                        backend="vtracer",
                        params={"preset": preset},
                        param_hash=f"preset_{preset}"
                    )
        
        # Generate from parameter sweep
        if sweep_config:
            keys = list(sweep_config.keys())
            value_lists = list(sweep_config.values())
            
            for combo in itertools.product(*value_lists):
                if candidate_count >= self.max_candidates:
                    return
                
                param_dict = dict(zip(keys, combo))
                
                # Create full params by merging with defaults
                full_params = VTracerParams(
                    **{**VTRACER_PRESETS["default"].__dict__, **param_dict}
                )
                
                param_hash = self._generate_param_hash(param_dict)
                output_path = os.path.join(
                    self.output_dir,
                    f"vt_sweep_{param_hash}.svg"
                )
                
                if self.vtracer.convert(image_path, output_path, full_params):
                    candidate_count += 1
                    yield CandidateInfo(
                        path=output_path,
                        backend="vtracer",
                        params=param_dict,
                        param_hash=param_hash
                    )
    
    def generate_potrace_candidates(
        self,
        image: np.ndarray,
        sweep_config: Dict = None,
        presets: List[str] = None
    ) -> Generator[CandidateInfo, None, None]:
        """
        Generate Potrace candidates with parameter sweep.
        
        Args:
            image: Input image (numpy array)
            sweep_config: Parameter sweep configuration
            presets: List of preset names to include
            
        Yields:
            CandidateInfo for each generated candidate
        """
        if not self.potrace.is_available():
            print("Warning: Potrace not available, skipping...")
            return
        
        candidate_count = 0
        
        # Generate from presets
        if presets:
            for preset in presets:
                if candidate_count >= self.max_candidates:
                    return
                
                params = POTRACE_PRESETS.get(preset)
                if not params:
                    continue
                
                output_path = os.path.join(
                    self.output_dir,
                    f"pt_preset_{preset}.svg"
                )
                
                if self.potrace.convert(image, output_path, params):
                    candidate_count += 1
                    yield CandidateInfo(
                        path=output_path,
                        backend="potrace",
                        params={"preset": preset},
                        param_hash=f"preset_{preset}"
                    )
        
        # Generate from sweep
        if sweep_config:
            keys = list(sweep_config.keys())
            value_lists = list(sweep_config.values())
            
            for combo in itertools.product(*value_lists):
                if candidate_count >= self.max_candidates:
                    return
                
                param_dict = dict(zip(keys, combo))
                
                full_params = PotraceParams(
                    **{**POTRACE_PRESETS["default"].__dict__, **param_dict}
                )
                
                param_hash = self._generate_param_hash(param_dict)
                output_path = os.path.join(
                    self.output_dir,
                    f"pt_sweep_{param_hash}.svg"
                )
                
                if self.potrace.convert(image, output_path, full_params):
                    candidate_count += 1
                    yield CandidateInfo(
                        path=output_path,
                        backend="potrace",
                        params=param_dict,
                        param_hash=param_hash
                    )
    
    def generate_all_candidates(
        self,
        image_path: str,
        image_array: np.ndarray,
        primary_backend: BackendType,
        mode: str = "stock"
    ) -> List[CandidateInfo]:
        """
        Generate candidates from all relevant backends.
        
        Args:
            image_path: Path to preprocessed image
            image_array: Image as numpy array (for Potrace)
            primary_backend: Primary backend from router
            mode: 'stock' (thorough), 'quick', or 'minimal'
            
        Returns:
            List of all generated candidates
        """
        candidates = []
        
        # Select sweep configs based on mode
        if mode == "stock":
            vt_sweep = VTRACER_SWEEP_STOCK
            pt_sweep = POTRACE_SWEEP_STOCK
            vt_presets = ["poster", "smooth", "sharp"]
            pt_presets = ["default", "smooth", "clean"]
        elif mode == "quick":
            vt_sweep = VTRACER_SWEEP_QUICK
            pt_sweep = POTRACE_SWEEP_QUICK
            vt_presets = ["poster"]
            pt_presets = ["default"]
        else:  # minimal
            vt_sweep = None
            pt_sweep = None
            vt_presets = ["poster"]
            pt_presets = ["default"]
        
        # Generate based on primary backend
        if primary_backend in [BackendType.VTRACER, BackendType.VTRACER_PHOTO]:
            # VTracer is primary, add more presets
            for info in self.generate_vtracer_candidates(
                image_path, 
                sweep_config=vt_sweep,
                presets=vt_presets
            ):
                candidates.append(info)
            
            # Add some Potrace as fallback
            if pt_presets:
                for info in self.generate_potrace_candidates(
                    image_array,
                    sweep_config=None,
                    presets=pt_presets[:1]
                ):
                    candidates.append(info)
        
        elif primary_backend == BackendType.POTRACE:
            # Potrace is primary
            for info in self.generate_potrace_candidates(
                image_array,
                sweep_config=pt_sweep,
                presets=pt_presets
            ):
                candidates.append(info)
            
            # Add some VTracer as fallback
            if vt_presets:
                for info in self.generate_vtracer_candidates(
                    image_path,
                    sweep_config=None,
                    presets=["bw"]
                ):
                    candidates.append(info)
        
        return candidates
    
    def cleanup(self):
        """Remove all generated candidates."""
        import shutil
        if os.path.exists(self.output_dir):
            shutil.rmtree(self.output_dir)
