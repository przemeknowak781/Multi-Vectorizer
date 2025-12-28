import subprocess
from pathlib import Path
import json

class SVGOOptimizer:
    def __init__(self, float_precision: int = 2):
        self.config = {
             "plugins": [
                {
                    "name": "preset-default",
                    "params": {
                        "overrides": {
                            # Disable plugins that might be too aggressive for technical drawings if needed
                            "removeViewBox": False,
                        }
                    }
                },
                {
                    "name": "cleanupNumericValues",
                    "params": {
                        "floatPrecision": float_precision
                    }
                },
                 {
                    "name": "convertPathData",
                    "params": {
                        "floatPrecision": float_precision
                    }
                }
             ]
        }

    def optimize(self, input_svg: str) -> str:
        """
        Optimizes SVG content using SVGO via subprocess.
        Input: SVG content string
        Output: Optimized SVG content string
        """
        
        # We need to pass config to SVGO. 
        # Writing config to a temporary file might be safest or passing via command line arguments.
        # SVGO CLI supports --config with a file.
        # Alternatively, newer SVGO versions accept config in specific ways.
        # Simplest is to rely on standard stdin/stdout piping.
        
        # But for complex config, a file is better.
        # Let's write a temp config file in the current working directory?
        # Or better, just use standard preset since we want float precision mainly.
        # CLI argument --precision is available in some versions? No, usually via config.

        # Let's try to construct a minimal config file on the fly if needed, or assume default best practices + precision.
        
        # Note: "npm install -g svgo" installs the binary `svgo`.
        
        try:
            # Simplification: Use command line args where possible to avoid Node ESM config issues.
            # svgo --precision=2
            cmd = ['svgo', '-', '-o', '-', f'--precision={self.config["plugins"][1]["params"]["floatPrecision"]}']
            
            # If we really need plugins, we can pass them as a JSON string via --config '{"plugins": ...}' 
            # BUT: Windows quoting is nightmare.
            # Best approach: Write a .cjs file (CommonJS) which Node handles fine.
            import tempfile
            
            # Construct CommonJS config content
            cjs_content = f"module.exports = {json.dumps(self.config)};"
            
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.cjs') as tmp_config:
                 tmp_config.write(cjs_content)
                 tmp_config_path = tmp_config.name
            
            process = subprocess.Popen(
                ['svgo', '-', '-o', '-', '--config', tmp_config_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                shell=True
            )
            
            stdout, stderr = process.communicate(input=input_svg)
            
            # Clean up
            try:
                Path(tmp_config_path).unlink()
            except:
                pass

            if process.returncode != 0:
                print(f"SVGO Error: {stderr}")
                return input_svg # Return original on failure
            
            return stdout
            
        except Exception as e:
            print(f"SVGO Execution failed: {e}")
            return input_svg

