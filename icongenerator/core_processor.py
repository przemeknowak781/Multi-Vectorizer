import cv2
import numpy as np
from sklearn.cluster import MiniBatchKMeans
import vtracer
import os
import subprocess
import torch
import tempfile
from pathlib import Path
from PIL import Image

# Helper to check for SVGO
def check_svgo():
    try:
        subprocess.run(['svgo', '--version'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, shell=True)
        return True
    except:
        return False

class IconProcessor:
    def __init__(self):
        self.upsampler = None
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        print(f"IconProcessor initialized on {self.device}")

    def _load_upsampler(self):
        if self.upsampler is not None:
            return

        try:
            # --- Monkeypatch for basicsr compatibility with newer torchvision ---
            import sys
            import types
            import torchvision.transforms.functional as F
            
            if 'torchvision.transforms.functional_tensor' not in sys.modules:
                ft = types.ModuleType('torchvision.transforms.functional_tensor')
                ft.rgb_to_grayscale = F.rgb_to_grayscale
                sys.modules['torchvision.transforms.functional_tensor'] = ft
            # --------------------------------------------------------------------

            from basicsr.archs.rrdbnet_arch import RRDBNet
            from realesrgan import RealESRGANer
            
            # Using RealESRGAN_x4plus as a general robust model, 
            # or RealESRGAN_x4plus_anime_6B if specifically requested and weights available.
            # For simplicity and robustness with standard `realesrgan` pip package, 
            # we will attempt to download/use default weights if possible or provided.
            # The prompt mentions RealESRGAN_x4plus_anime_6B.
            
            # Note: The pypi 'realesrgan' package might expect manual weight handling 
            # or use specific model names. 
            # We'll use a standard configuration for x4plus for now unless anime weights file is guaranteed to be present.
            # Assuming standard behavior for now.
            
            model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
            
            # Weights handling is tricky without automatic download.
            # We will use the instance's default behavior or try to find weights.
            # If standard RealESRGANer is initialized without model_path, it might fail or need it.
            # Let's assume the user environment has weights or we try to use it minimally.
            # Since I can't guarantee internet access for weights download inside python script easily without extra code,
            # I will try to use the one from 'upscaler.py' logic or standard.
            
            # Check for weights file locally
            weights_dir = 'weights'
            os.makedirs(weights_dir, exist_ok=True)
            weights_path = os.path.join(weights_dir, 'RealESRGAN_x4plus.pth')
            
            if not os.path.exists(weights_path):
                print(f"Weights not found at {weights_path}. Downloading...")
                try:
                    import urllib.request
                    url = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth"
                    urllib.request.urlretrieve(url, weights_path)
                    print("Download complete.")
                except Exception as e:
                    print(f"Failed to download weights: {e}")
                    self.upsampler = None
                    return

            if not os.path.exists(weights_path):
                print("Weights still missing after download attempt.")
                self.upsampler = None
                return
            
            self.upsampler = RealESRGANer(
                scale=4,
                model_path=weights_path,
                model=model,
                tile=0,
                tile_pad=10,
                pre_pad=0,
                half=True if self.device == 'cuda' else False,
                device=self.device,
            )
        except ImportError as e:
            print(f"RealESRGAN not installed or failed to import: {e}")
            import traceback
            traceback.print_exc()
        except Exception as e:
            print(f"Failed to load upsampler: {e}")
            import traceback
            traceback.print_exc()

    def upscale_image(self, image: Image.Image, force: bool = False) -> Image.Image:
        """
        Smart Upscale: Upscales only if dimensions < 1000px, unless forced.
        """
        w, h = image.size
        if not force and max(w, h) >= 1000:
            print(f"Skipping upscale (Size {w}x{h} >= 1000px)")
            return image

        print(f"DEBUG: Upscaling TRIGGERED for ({w}x{h})...")
        self._load_upsampler()
        
        if self.upsampler is None:
            print("DEBUG: Upsampler is NONE, skipping.")
            return image

        print("DEBUG: Upsampler loaded. Processing...")
        # Convert PIL -> CV2 (BGR)
        img_np = np.array(image)
        img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)

        try:
            output, _ = self.upsampler.enhance(img_bgr, outscale=4)
            # Convert back to PIL (RGB)
            output_rgb = cv2.cvtColor(output, cv2.COLOR_BGR2RGB)
            print("DEBUG: Upscale completed.")
            return Image.fromarray(output_rgb)
        except Exception as e:
            print(f"Upscale failed: {e}")
            return image

    def preview_filters(self, image: Image.Image, n_colors=16, sharpness=1.0, denoise=1) -> Image.Image:
        """
        Fast Preview Filters: Unsharp Mask, Quantization (Optimized), Denoise.
        Returns PIL Image.
        """
        # Convert to CV2
        img_np = np.array(image)
        img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
        
        # 1. Denoise (Fast)
        if denoise > 0:
            # Using simple Median Blur for speed based on slider 0-10
            # Kernel must be odd: 1, 3, 5...
            ksize = int(denoise)
            if ksize % 2 == 0: ksize += 1
            if ksize > 1:
                img_bgr = cv2.medianBlur(img_bgr, ksize)

        # 2. Unsharp Mask (Sharpening)
        if sharpness > 0:
            gaussian = cv2.GaussianBlur(img_bgr, (0, 0), 2.0)
            img_bgr = cv2.addWeighted(img_bgr, 1.0 + sharpness, gaussian, -sharpness, 0)
            
        # 3. Color Quantization (Optimized)
        if n_colors < 256: # If 256 or more, skip quantization essentially
            # Convert to LAB
            img_lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB)
            h, w, c = img_lab.shape
            
            # Optimization: Downscale for K-Means fitting
            fit_h, fit_w = h, w
            if max(h, w) > 256:
                scale = 256.0 / max(h, w)
                fit_w, fit_h = int(w * scale), int(h * scale)
                img_small = cv2.resize(img_lab, (fit_w, fit_h), interpolation=cv2.INTER_NEAREST)
            else:
                img_small = img_lab
                
            img_small_flat = img_small.reshape((fit_h * fit_w, c))
            
            # Fit K-Means
            kmeans = MiniBatchKMeans(n_clusters=int(n_colors), batch_size=2048, random_state=42, n_init='auto')
            kmeans.fit(img_small_flat)
            
            # Predict on full image
            img_flat = img_lab.reshape((h * w, c))
            labels = kmeans.predict(img_flat)
            quantized_flat = kmeans.cluster_centers_[labels].astype("uint8")
            quantized_lab = quantized_flat.reshape((h, w, c))
            
            img_bgr = cv2.cvtColor(quantized_lab, cv2.COLOR_LAB2BGR)

        return Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))

    def trace_vector(self, image: Image.Image, corner=45, speckle=4, mode='spline', hierarchical='stacked') -> str:
        """
        Runs VTracer on the processed image. Returns path to SVG file.
        """
        # Save temp input for VTracer
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp_in:
            tmp_in_path = tmp_in.name
        
        image.save(tmp_in_path)
        
        # Temp output
        with tempfile.NamedTemporaryFile(suffix='.svg', delete=False) as tmp_out:
            tmp_out_path = tmp_out.name
        # Close handles to allow external processes to use them
            
        try:
            # Map 'mode'
            # agents-new.md says: "VTracer... spline (Bezier curves), never polygon"
            # improvements-new.md says: "Mode: Radio ... spline, polygon"
            # I will allow the parameter but default to spline.
            
            vtracer.convert_image_to_svg_py(
                tmp_in_path,
                tmp_out_path,
                colormode='color',
                hierarchical=hierarchical,
                mode=mode,
                filter_speckle=int(speckle),
                corner_threshold=int(corner),
                path_precision=8,
                layer_difference=16
            )
            
            # SVGO Optimization
            if check_svgo():
                self._run_svgo(tmp_out_path)
            
            return tmp_out_path
            
        except Exception as e:
            print(f"Tracing failed: {e}")
            return None
        finally:
            if os.path.exists(tmp_in_path):
                os.unlink(tmp_in_path)

    def _run_svgo(self, file_path):
        # SVGO via subprocess
        # Config: floatPrecision: 2
        try:
            # Command line args for Precision=2
            cmd = ['svgo', file_path, '--precision=2']
            if os.name == 'nt':
                 subprocess.run(cmd, shell=True, check=True)
            else:
                 subprocess.run(cmd, check=True)
        except Exception as e:
            print(f"SVGO failed: {e}")

