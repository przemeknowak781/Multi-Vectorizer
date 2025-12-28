import cv2
import numpy as np
from pathlib import Path
from typing import Tuple, Optional

class ImageLoader:
    @staticmethod
    def load(path: str) -> np.ndarray:
        """
        Loads an image from the specified path.
        Preserves the Alpha channel if present.
        Returns image in BGRA/BGR format (OpenCV standard).
        Raises FileNotFoundError or ValueError if loading fails.
        """
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Image not found: {path}")
        
        # Load with IMREAD_UNCHANGED to keep alpha channel
        image = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        
        if image is None:
             raise ValueError(f"Failed to load image: {path}")

        return image

    @staticmethod
    def save(path: str, image: np.ndarray) -> bool:
        """
        Saves the image to the specified path.
        """
        # Ensure directory exists
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        return cv2.imwrite(path, image)
    
    @staticmethod
    def get_resoluton(image: np.ndarray) -> Tuple[int, int]:
        """Returns (width, height)"""
        h, w = image.shape[:2]
        return w, h
    
    @staticmethod
    def has_alpha(image: np.ndarray) -> bool:
        if len(image.shape) < 3:
            return False
        return image.shape[2] == 4
