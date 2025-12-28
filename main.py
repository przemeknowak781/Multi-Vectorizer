import argparse
import sys
from pathlib import Path
from icongenerator.orchestrator import Orchestrator

def main():
    parser = argparse.ArgumentParser(description="Ultra-High Fidelity Icon Vectorizer")
    parser.add_argument("input", help="Path to input image")
    parser.add_argument("output", help="Path to output SVG")
    parser.add_argument("--fidelity", choices=['Low', 'High', 'Ultra'], default='High', help="Fidelity level")
    parser.add_argument("--mode", choices=['Icon', 'Logo', 'Illustration'], default='Icon', help="Processing mode")
    
    args = parser.parse_args()
    
    input_path = Path(args.input).resolve()
    output_path = Path(args.output).resolve()
    
    if not input_path.exists():
        print(f"Error: Input file does not exist: {input_path}")
        sys.exit(1)
        
    orch = Orchestrator()
    orch.process(str(input_path), str(output_path), fidelity=args.fidelity, mode=args.mode)

if __name__ == "__main__":
    main()
