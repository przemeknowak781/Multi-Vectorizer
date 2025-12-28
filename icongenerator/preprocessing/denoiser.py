import cv2
import numpy as np

class Denoiser:
    @staticmethod
    def apply_median_filter(image: np.ndarray, kernel_size: int = 3) -> np.ndarray:
        """
        Applies a median filter to remove noise (e.g. JPEG artifacts).
        kernel_size must be an odd integer (default 3).
        """
        if kernel_size % 2 == 0:
             kernel_size += 1
        
        return cv2.medianBlur(image, kernel_size)
