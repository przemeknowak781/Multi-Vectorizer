import unittest
import cv2
import numpy as np
import os
from pathlib import Path
import shutil
from icongenerator.orchestrator import Orchestrator

class TestIconGenerator(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path("tests/output")
        self.test_dir.mkdir(parents=True, exist_ok=True)
        self.orch = Orchestrator()

    def create_dummy_image(self, name, width=100, height=100, type="simple"):
        path = self.test_dir / f"{name}.png"
        img = np.zeros((height, width, 3), dtype=np.uint8)
        
        if type == "simple":
            # Red Square on Blue bg
            img[:] = [255, 0, 0] # Blue
            cv2.rectangle(img, (20, 20), (80, 80), (0, 0, 255), -1) # Red
        elif type == "gradient":
            # Gradient
            for i in range(width):
                c = int(255 * i / width)
                img[:, i] = [c, c, c]
        elif type == "noisy":
            # Noise
            noise = np.random.randint(0, 256, (height, width, 3), dtype=np.uint8)
            img = noise
            
        cv2.imwrite(str(path), img)
        return str(path)

    def test_simple_shape_processing(self):
        input_path = self.create_dummy_image("simple_shape", 64, 64, "simple") # Low res
        output_path = self.test_dir / "simple_shape.svg"
        
        self.orch.process(input_path, str(output_path), fidelity="High", mode="Icon")
        
        self.assertTrue(output_path.exists())
        self.assertGreater(output_path.stat().st_size, 0)
        
    def test_upscaling_trigger(self):
        # Very small image
        input_path = self.create_dummy_image("tiny", 32, 32, "simple")
        output_path = self.test_dir / "tiny.svg"
        
        self.orch.process(input_path, str(output_path))
        self.assertTrue(output_path.exists())

    def tearDown(self):
        # Cleanup
        # shutil.rmtree(self.test_dir)
        pass

if __name__ == '__main__':
    unittest.main()
