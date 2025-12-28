<div align="center">

# 🎨 Multi-Vectorizer

### Professional-Grade Icon Vectorization Pipeline

[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776ab?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Gradio](https://img.shields.io/badge/Gradio-UI-ff6f00?style=for-the-badge&logo=gradio&logoColor=white)](https://gradio.app/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)](LICENSE)

*Transform raster images into stock-quality SVG icons with AI-powered quality assurance*

[Features](#-features) • [Installation](#-installation) • [Quick Start](#-quick-start) • [Architecture](#-architecture) • [API](#-api-reference)

---

</div>

## ✨ Features

<table>
<tr>
<td width="50%">

### 🏆 Stock Quality Pipeline
- **Automated QA Gate** with visual similarity scoring
- **Multi-backend routing** (VTracer, Potrace)
- **Parameter sweep** to find optimal settings
- **Retry mechanism** for consistent quality

</td>
<td width="50%">

### 🤖 AI-Assisted Generation
- **Ollama integration** for local LLM inference
- **Icon description to SVG** generation
- **Image-to-SVG** with vision models
- **Automatic model detection**

</td>
</tr>
<tr>
<td width="50%">

### ⚡ Smart Preprocessing
- **AI Upscaling** (RealESRGAN)
- **K-Means color quantization**
- **Adaptive denoising**
- **Edge-preserving filters**

</td>
<td width="50%">

### 📊 Quality Metrics
- **Pixel similarity** analysis
- **Edge detection** comparison
- **SSIM scoring**
- **SVG complexity** optimization

</td>
</tr>
</table>

---

## 🚀 Installation

### Prerequisites

- **Python 3.12+**
- **CUDA-capable GPU** (recommended for AI upscaling)
- **Ollama** (optional, for AI assistant)
- **SVGO** (optional, for SVG optimization)

### Quick Install

```bash
# Clone the repository
git clone https://github.com/przemeknowak781/Multi-Vectorizer.git
cd Multi-Vectorizer

# Create virtual environment (using uv - recommended)
uv venv
uv pip install -e .

# Or with pip
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -e .
```

### Optional Dependencies

```bash
# Install Ollama for AI features
# Download from https://ollama.ai

# Pull a code-focused model
ollama pull codellama

# Install SVGO globally (Node.js required)
npm install -g svgo
```

---

## 🎯 Quick Start

### Launch the Web UI

```bash
# Using the batch file (Windows)
run_app_v2.bat

# Or directly with Python
python app_v2.py
```

This opens a Gradio interface at `http://localhost:7860` with three tabs:

| Tab | Description |
|-----|-------------|
| 🏆 **Stock Quality** | Automated pipeline with QA gate - best for production-ready assets |
| ⚙️ **Manual Pipeline** | Fine-grained control over each processing step |
| ✨ **AI Assist** | Generate icons from text descriptions using local LLMs |

---

## 🏗️ Architecture

```mermaid
graph TB
    subgraph "Input"
        A[Raster Image]
    end
    
    subgraph "Preprocessing"
        B[AI Upscale]
        C[Color Quantization]
        D[Denoise & Sharpen]
    end
    
    subgraph "Vectorization"
        E[Backend Router]
        F[VTracer]
        G[Potrace]
        H[Parameter Sweep]
    end
    
    subgraph "Quality Assurance"
        I[QA Gate]
        J[Similarity Check]
        K[Complexity Analysis]
        L[Seam Detection]
    end
    
    subgraph "Output"
        M[Stock-Quality SVG]
    end
    
    A --> B --> C --> D --> E
    E --> F & G
    F & G --> H --> I
    I --> J & K & L
    J & K & L --> M
```

### Core Modules

| Module | Purpose |
|--------|---------|
| `icongenerator/pipeline/` | Stock quality orchestration, candidate generation, retry logic |
| `icongenerator/preprocessing/` | Image enhancement, upscaling, quantization |
| `icongenerator/vectorization/` | VTracer, Potrace wrappers, intelligent backend routing |
| `icongenerator/quality/` | QA gate, similarity metrics, complexity analysis |
| `icongenerator/postprocessing/` | Geometry processing, SVGO optimization |

---

## 📖 API Reference

### Stock Quality Pipeline

```python
from icongenerator.pipeline.stock_pipeline import StockQualityPipeline

pipeline = StockQualityPipeline(
    output_dir="output_stock",
    mode="stock",           # 'stock', 'quick', or 'minimal'
    min_quality_score=0.75  # QA threshold (0.0-1.0)
)

result = pipeline.process(
    image_source="input.png",
    output_name="my_icon",
    n_colors=16,            # Optional color limit
    verbose=True
)

if result.success:
    print(f"✅ SVG saved to: {result.svg_path}")
    print(f"📊 Quality score: {result.qa_result.overall_score:.1%}")
```

### Core Processor

```python
from icongenerator.core_processor import IconProcessor

processor = IconProcessor()

# 1. Upscale (if needed)
upscaled = processor.upscale_image(pil_image)

# 2. Preview with filters
preview = processor.preview_filters(
    upscaled,
    n_colors=16,
    sharpness=1.0,
    denoise=1
)

# 3. Generate vector
svg_path = processor.trace_vector(
    preview,
    corner=45,
    speckle=4,
    mode='spline'
)
```

### AI Engine

```python
from icongenerator.ai_engine import AIEngine

ai = AIEngine()

# Check available models
print(ai.get_models())

# Generate SVG from description
svg_code = ai.generate_svg("minimalist fox logo")

# Render to PNG for preview
ai.render_svg_to_png(svg_code, "preview.png")
```

---

## ⚙️ Configuration

### Pipeline Modes

| Mode | Description | Use Case |
|------|-------------|----------|
| `stock` | Full parameter sweep with retry logic | Production assets |
| `quick` | Reduced parameter space, faster | Rapid prototyping |
| `minimal` | Single best-guess parameters | Quick previews |

### Quality Gate Thresholds

```python
QualityGate(
    min_similarity=0.70,     # Minimum visual similarity score
    min_seam_score=0.80,     # Seam detection threshold
    raster_sizes=[256, 512], # Comparison resolutions
)
```

### Vectorization Parameters

| Parameter | Range | Description |
|-----------|-------|-------------|
| `corner` | 0-180 | Corner detection sensitivity (degrees) |
| `speckle` | 1-10 | Smoothing intensity |
| `mode` | spline/polygon | Curve type for paths |

---

## 📁 Project Structure

```
Multi-Vectorizer/
├── app_v2.py                 # Gradio web interface
├── icongenerator/
│   ├── core_processor.py     # Main processing logic
│   ├── ai_engine.py          # Ollama integration
│   ├── orchestrator.py       # Pipeline orchestration
│   ├── pipeline/
│   │   ├── stock_pipeline.py # Stock quality pipeline
│   │   ├── candidate_generator.py
│   │   └── retry_agent.py
│   ├── preprocessing/
│   │   ├── upscaler.py       # RealESRGAN wrapper
│   │   ├── quantizer.py      # K-Means quantization
│   │   ├── denoiser.py       # Noise reduction
│   │   └── enhanced_filters.py
│   ├── vectorization/
│   │   ├── vtracer_wrapper.py
│   │   ├── potrace_wrapper.py
│   │   └── router.py         # Backend selection
│   ├── quality/
│   │   ├── qa_gate.py        # Quality gate orchestrator
│   │   ├── similarity.py     # Visual comparison
│   │   └── complexity.py     # SVG analysis
│   └── postprocessing/
│       ├── geometry_processor.py
│       └── svgo_optimizer.py
├── tests/
│   └── test_pipeline.py
├── weights/                   # Model weights (auto-downloaded)
├── pyproject.toml
└── README.md
```

---

## 🧪 Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test
python -m pytest tests/test_pipeline.py::TestIconGenerator::test_simple_shape_processing
```

---

## 🤝 Contributing

Contributions are welcome! Please read our [Contributing Guidelines](CONTRIBUTING.md) before submitting a PR.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgements

- [VTracer](https://github.com/nicbou/vtracer) - Rust-based image vectorization
- [RealESRGAN](https://github.com/xinntao/Real-ESRGAN) - AI upscaling
- [Gradio](https://gradio.app/) - Web UI framework
- [Ollama](https://ollama.ai/) - Local LLM inference

---

<div align="center">

**Made with ❤️ for the creative community**

[⬆️ Back to Top](#-multi-vectorizer)

</div>
