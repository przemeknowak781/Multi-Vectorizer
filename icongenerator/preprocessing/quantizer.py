import cv2
import numpy as np
from sklearn.cluster import MiniBatchKMeans
from typing import Optional

class ColorQuantizer:
    def __init__(self):
        pass

    def quantize(self, image: np.ndarray, n_colors: Optional[int] = None, max_colors: int = 32) -> np.ndarray:
        """
        Quantizes the image to reduce the number of colors.
        Uses CIELAB color space for better perceptual results.
        If n_colors is None, tries to determine optimal k using elbow method.
        """
        # 1. Handle Alpha if present
        has_alpha = False
        alpha = None
        if image.shape[2] == 4:
            has_alpha = True
            alpha = image[:, :, 3]
            rgb = image[:, :, :3]
        else:
            rgb = image
        
        # 2. Convert BGR (OpenCV) to Lab
        # OpenCV BGR -> Lab
        lab = cv2.cvtColor(rgb, cv2.COLOR_BGR2Lab)
        
        h, w, c = lab.shape
        data = lab.reshape((-1, 3))
        
        # 3. Determine K if not provided
        if n_colors is None:
            n_colors = self._elbow_method(data, max_k=max_colors)
            print(f"Auto-selected colors: {n_colors}")
        
        # 4. K-Means
        kmeans = MiniBatchKMeans(n_clusters=n_colors, batch_size=4096, n_init=3, random_state=42)
        labels = kmeans.fit_predict(data)
        centers = kmeans.cluster_centers_.astype("uint8")
        
        # 5. Reconstruct
        quantized_lab = centers[labels].reshape((h, w, 3))
        quantized_bgr = cv2.cvtColor(quantized_lab, cv2.COLOR_Lab2BGR)
        
        # 6. Restore Alpha
        if has_alpha:
             quantized_img = np.dstack((quantized_bgr, alpha))
        else:
             quantized_img = quantized_bgr
             
        return quantized_img

    def _elbow_method(self, data: np.ndarray, max_k: int = 32) -> int:
        """
        Heuristic to find optimal k using the Elbow Method.
        Checks k=2, 4, 8, 16, 24, 32.
        """
        Ks = [2, 4, 8, 16, 24, 32]
        Ks = [k for k in Ks if k <= max_k]
        
        if len(Ks) == 0:
            return max_k

        # Sample data for speed
        if len(data) > 10000:
             indices = np.random.choice(len(data), 10000, replace=False)
             sample_data = data[indices]
        else:
             sample_data = data
             
        inertias = []
        for k in Ks:
            km = MiniBatchKMeans(n_clusters=k, batch_size=2048, n_init=3, random_state=42)
            km.fit(sample_data)
            inertias.append(km.inertia_)
            
        # Find elbow (Curve bend)
        # We look for the point where adding more clusters gives diminishing returns.
        # Improvement: (Inertia[i] - Inertia[i+1]) / Inertia[i]
        
        best_k = Ks[0]
        for i in range(len(inertias) - 1):
            improvement = (inertias[i] - inertias[i+1]) / inertias[i]
            # If improvement is significant (> 15%), we assume the next K is better.
            # If improvement is small, we stop at current K (or next K if valid?).
            # Actually, if improvement is big, we go to next.
            if improvement > 0.15: 
                 best_k = Ks[i+1]
            else:
                 # Diminishing returns, stop here
                 break
        
        return best_k
