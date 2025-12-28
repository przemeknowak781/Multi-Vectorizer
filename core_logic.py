import cv2
import numpy as np
from sklearn.cluster import MiniBatchKMeans
import vtracer
import os

def posterize_image(image_path, n_colors=4):
    """
    Reduces the image palette to n_colors using K-Means clustering in CIELAB space.
    Essential for removing gradients and noise in geometric logos.
    """
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not load image at {image_path}")
        
    # Convert to LAB space for better perceptual color grouping
    img_lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB) 
    h, w, c = img_lab.shape
    image_reshaped = img_lab.reshape((h * w, c))
    
    # Fast clustering
    kmeans = MiniBatchKMeans(n_clusters=n_colors, batch_size=4096, random_state=0, n_init=3).fit(image_reshaped)
    quantized_lab = kmeans.cluster_centers_[kmeans.labels_].astype("uint8")
    quantized_lab = quantized_lab.reshape((h, w, c))
    
    # Back to BGR
    output_img = cv2.cvtColor(quantized_lab, cv2.COLOR_LAB2BGR)
    
    # Save to temp
    temp_path = "temp_posterized.png"
    cv2.imwrite(temp_path, output_img)
    return temp_path

def vectorizer_engine(img_path, col_count, speckle, corner, mode):
    # 1. Preprocessing (Posterization)
    clean_img_path = posterize_image(img_path, n_colors=int(col_count))
    
    # 2. VTracer Execution
    output_path = "output.svg"
    
    # Remove previous output if exists
    if os.path.exists(output_path):
        os.remove(output_path)
        
    vtracer.convert_image_to_svg_py(
        clean_img_path,
        output_path,
        colormode='color',
        hierarchical='stacked',    # Prevents white gaps between path boundaries
        mode=mode,                 # 'spline' for smooth curves, 'polygon' for sharp edges
        filter_speckle=int(speckle),# Noise reduction (px)
        corner_threshold=int(corner),# Controls vertex sharpness
        path_precision=8,
        layer_difference=16
    )
    return output_path
