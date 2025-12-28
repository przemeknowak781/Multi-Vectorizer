import re
import os
import io
import json
import requests
import subprocess

class AIEngine:
    def __init__(self):
        self.base_url = "http://127.0.0.1:11434"
        self.client_type = "ollama"
        self.model_id = None
        self.available_models = []
        
        # 1. Detect Models (Try HTTP first, then CLI)
        self.available_models = self._fetch_models_http()
        if not self.available_models:
             print("HTTP model list failed. Trying CLI...")
             self.available_models = self._fetch_models_cli()
             
        print(f"Ollama detected models: {self.available_models}")
        
        # 2. Select Model Strategy
        preferred = ['codellama', 'llama3', 'qwen', 'mistral', 'llama2']
        for p in preferred:
            for m in self.available_models:
                if p in m:
                    self.model_id = m
                    break
            if self.model_id: break
        
        if not self.model_id and self.available_models:
            self.model_id = self.available_models[0]
            
        # 3. Fallback
        if not self.available_models:
            print("No models detected via API or CLI.")
            self.available_models = ["codellama", "llama3"] 
            self.model_id = "codellama"

    def _fetch_models_http(self):
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=2)
            if r.status_code == 200:
                data = r.json()
                return [m['name'] for m in data.get('models', [])]
        except Exception as e:
            print(f"Ollama HTTP check failed: {e}")
        return []

    def _fetch_models_cli(self):
        try:
            # shell=True for windows path resolution often helps
            result = subprocess.run(["ollama", "list"], capture_output=True, text=True, shell=True)
            if result.returncode == 0:
                # Parse output. Header line, then models.
                lines = result.stdout.strip().split('\n')
                models = []
                for line in lines[1:]: # Skip header
                    if line.strip():
                        parts = line.split()
                        if parts:
                            models.append(parts[0])
                return models
        except Exception as e:
            print(f"Ollama CLI check failed: {e}")
        return []

    def get_models(self):
        return self.available_models

    def set_model(self, model_name):
        self.model_id = model_name
        print(f"Switched model to: {self.model_id}")

    def generate_svg(self, prompt, image_files=None):
        if not self.model_id:
             return "No model selected/available."

        try:
            # Enhanced System Prompt
            system_msg = (
                "You are an expert SVG icon designer. "
                "Your task is to generate valid, professional SVG code for an icon based on the user's description. "
                "Rules:\n"
                "1. Use a standard 512x512 canvas (viewBox='0 0 512 512').\n"
                "2. Use <path> elements with clean geometry. Avoid simple primitives like <rect> unless necessary for composition.\n"
                "3. Ensure the icon is centered and scaled appropriately.\n"
                "4. Use a solid fill color (e.g., #000000) unless specified otherwise.\n"
                "5. Return ONLY the SVG code block. No markdown, no explanations.\n"
                "6. Do not wrap in ```xml or ```svg blocks if possible, just the raw code."
            )
            
            messages = [{'role': 'system', 'content': system_msg}]
            
            # User content
            msg_payload = {'role': 'user', 'content': f"Create an icon for: {prompt}"}
            
            # Handle Images
            if image_files:
                import base64
                b64_images = []
                for img_path in image_files:
                    if os.path.exists(img_path):
                         with open(img_path, "rb") as image_file:
                            b64_string = base64.b64encode(image_file.read()).decode('utf-8')
                            b64_images.append(b64_string)
                if b64_images:
                    msg_payload['images'] = b64_images

            messages.append(msg_payload)

            payload = {
                "model": self.model_id,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.3 # Lower temp for more deterministic code
                }
            }

            r = requests.post(f"{self.base_url}/api/chat", json=payload, timeout=60)
            if r.status_code == 200:
                resp_json = r.json()
                content = resp_json.get('message', {}).get('content', '')
                svg = self._extract_svg(content)
                
                # Post-processing: Inject viewBox if missing
                if svg and "<svg" in svg and "viewBox" not in svg:
                    svg = svg.replace("<svg", '<svg viewBox="0 0 512 512"', 1)
                
                return svg
            else:
                return f"Ollama API Error {r.status_code}: {r.text}"
                
        except Exception as e:
            return f"Inference Error: {e}"

    def render_svg_to_png(self, svg_code, output_path):
        """
        Renders SVG code to PNG using cairosvg.
        Returns output_path on success, None on failure.
        """
        try:
            import cairosvg
            cairosvg.svg2png(bytestring=svg_code.encode('utf-8'), write_to=output_path)
            return output_path
        except ImportError:
            # print("CairoSVG not installed.") 
            return None
        except OSError:
            # print(f"CairoSVG Logic Error...")
            return None
        except Exception:
            return None

    def _extract_svg(self, text):
        # Regex to find <svg ... > ... </svg>
        # Dotall to match newlines
        match = re.search(r'(<svg[^>]*>.*?</svg>)', text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1)
            
        # Fallback: look for generic xml if svg tag missing headers
        if 'xmlns="http://www.w3.org/2000/svg"' in text:
             start = text.find('<svg')
             end = text.find('</svg>') + 6
             if start != -1 and end != -1:
                 return text[start:end]
                 
        return text

