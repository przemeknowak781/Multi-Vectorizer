# Architecture Documentation

This document provides a deep-dive into the Multi-Vectorizer architecture, explaining how the system transforms raster images into stock-quality SVG icons.

---

## 🎯 Design Philosophy

Multi-Vectorizer is built around three core principles:

1. **Quality First** - Every output passes through a quality gate
2. **Flexibility** - Multiple backends and strategies for different use cases
3. **Intelligence** - AI-powered preprocessing and decision-making

---

## 📊 High-Level Architecture

```mermaid
graph TB
    subgraph "User Interface Layer"
        UI[Gradio Web UI]
        API[Python API]
    end
    
    subgraph "Application Layer"
        CP[Core Processor]
        SP[Stock Pipeline]
        AI[AI Engine]
    end
    
    subgraph "Processing Layer"
        PP[Preprocessing]
        VZ[Vectorization]
        POST[Postprocessing]
        QA[Quality Assurance]
    end
    
    subgraph "Backend Layer"
        VT[VTracer]
        PT[Potrace]
        OL[Ollama]
        ESRGAN[RealESRGAN]
    end
    
    UI --> CP & SP & AI
    API --> CP & SP & AI
    CP --> PP --> VZ --> POST
    SP --> PP --> VZ --> QA --> POST
    AI --> OL
    PP --> ESRGAN
    VZ --> VT & PT
```

---

## 📁 Module Structure

### `icongenerator/pipeline/`

The pipeline module orchestrates the complete stock-quality workflow.

#### `stock_pipeline.py`

**Purpose**: Main entry point for stock-quality vectorization.

```python
class StockQualityPipeline:
    """
    Complete pipeline for generating stock-quality SVG icons.
    
    Pipeline stages:
    1. Preprocessing (denoise, upscale, quantize)
    2. Backend routing (select best vectorizer)
    3. Candidate generation (parameter sweep)
    4. Quality evaluation (QA gate)
    5. Retry logic (if quality threshold not met)
    6. Postprocessing (optimization, geometry fixes)
    """
```

**Key Methods**:
| Method | Description |
|--------|-------------|
| `process()` | Main entry - processes single image |
| `_load_image()` | Handles various input types |
| `cleanup()` | Removes temporary files |

#### `candidate_generator.py`

**Purpose**: Generates multiple vectorization candidates with different parameters.

```python
@dataclass
class CandidateInfo:
    svg_path: str
    params: Dict
    backend: str
    quality_score: Optional[float]
```

**Strategy**:
1. Determines parameter ranges based on mode
2. Iterates through combinations
3. Tracks metadata for each candidate

#### `retry_agent.py`

**Purpose**: Implements retry logic when quality thresholds aren't met.

**Retry Strategies**:
- Adjust corner threshold
- Modify smoothing parameters
- Switch vectorization backend
- Apply different preprocessing

---

### `icongenerator/preprocessing/`

Image preparation before vectorization.

#### `upscaler.py`

**Purpose**: AI-powered image upscaling using RealESRGAN.

```mermaid
graph LR
    A[Input Image] --> B{Size Check}
    B -->|< 1000px| C[RealESRGAN 4x]
    B -->|≥ 1000px| D[Skip]
    C --> E[Upscaled Image]
    D --> E
```

**Features**:
- Lazy model loading
- Automatic size detection
- CUDA acceleration

#### `quantizer.py`

**Purpose**: K-Means color quantization for cleaner vectorization.

```python
def quantize_image(image, n_colors=16):
    """
    Reduces color palette using MiniBatch K-Means.
    
    Benefits for vectorization:
    - Cleaner path edges
    - Smaller file sizes
    - Better backend compatibility
    """
```

#### `enhanced_filters.py`

**Purpose**: Advanced image preprocessing filters.

**Available Filters**:
| Filter | Effect |
|--------|--------|
| Unsharp Mask | Edge enhancement |
| Bilateral | Edge-preserving denoise |
| Morphological | Noise removal |
| Adaptive Threshold | Contrast enhancement |

---

### `icongenerator/vectorization/`

Core vectorization backends and routing.

#### `router.py`

**Purpose**: Intelligent backend selection based on image characteristics.

```mermaid
graph TD
    A[Analyze Image] --> B{Color Count}
    B -->|1-2 colors| C[Potrace]
    B -->|3+ colors| D{Complexity}
    D -->|High| E[VTracer Detailed]
    D -->|Low| F[VTracer Fast]
```

**Routing Factors**:
- Number of colors
- Edge complexity
- Image dimensions
- Target output requirements

#### `vtracer_wrapper.py`

**Purpose**: Python wrapper for the VTracer Rust library.

**Key Parameters**:
```python
vtracer.convert_pixels_to_svg(
    pixels,
    size=(width, height),
    colormode='color',
    hierarchical='stacked',
    filter_speckle=4,    # Minimum area
    corner_threshold=45,  # Corner detection
    segment_length=4,     # Path sampling
    splice_threshold=45   # Path merging
)
```

#### `potrace_wrapper.py`

**Purpose**: Wrapper for Potrace bitmap-to-vector conversion.

**Best For**:
- Single-color images
- Binary/silhouette icons
- High-contrast designs

---

### `icongenerator/quality/`

Quality assurance and evaluation.

#### `qa_gate.py`

**Purpose**: Main quality evaluation orchestrator.

```python
@dataclass
class QAResult:
    passed: bool
    overall_score: float
    similarity_scores: Dict[str, float]
    complexity_analysis: Dict
    seam_score: float
    violations: List[str]
    recommendations: List[str]
```

**Evaluation Process**:
```mermaid
graph TB
    A[SVG Candidate] --> B[Rasterize at Multiple Sizes]
    B --> C[Compare to Reference]
    
    subgraph "Similarity Checks"
        C --> D[Pixel Similarity]
        C --> E[Edge Similarity]
        C --> F[SSIM Score]
    end
    
    D & E & F --> G[Weighted Average]
    
    H[SVG Analysis] --> I[Path Complexity]
    H --> J[Node Count]
    H --> K[File Size]
    
    G & I & J & K --> L{Pass Threshold?}
    L -->|Yes| M[✅ Accept]
    L -->|No| N[⚠️ Retry/Reject]
```

#### `similarity.py`

**Purpose**: Visual comparison algorithms.

**Metrics**:
| Metric | Description | Weight |
|--------|-------------|--------|
| Pixel | Direct pixel comparison | 0.3 |
| Edge | Canny edge matching | 0.4 |
| SSIM | Structural similarity | 0.3 |

#### `complexity.py`

**Purpose**: SVG structure analysis.

**Analyzed Properties**:
- Total path count
- Node (command) count
- File size in KB
- Grouping depth
- Transform complexity

---

### `icongenerator/postprocessing/`

Final optimization and cleanup.

#### `geometry_processor.py`

**Purpose**: SVG path optimization and cleanup.

**Operations**:
- Path simplification
- Redundant node removal
- Coordinate rounding
- Transform flattening

#### `svgo_optimizer.py`

**Purpose**: Integration with SVGO for production optimization.

```bash
svgo --config=preset-default --pretty input.svg -o output.svg
```

---

## 🔌 Integration Points

### Gradio Interface (`app_v2.py`)

Three-tab interface providing different interaction levels:

```python
with gr.Tabs():
    with gr.Tab("🏆 Stock Quality"):
        # Automated pipeline with QA
        
    with gr.Tab("⚙️ Manual Pipeline"):
        # Fine-grained control
        
    with gr.Tab("✨ AI Assist"):
        # LLM-based generation
```

### AI Engine (`ai_engine.py`)

Ollama integration for generative AI features:

```mermaid
sequenceDiagram
    participant User
    participant AIEngine
    participant Ollama
    
    User->>AIEngine: generate_svg("fox logo")
    AIEngine->>Ollama: POST /api/chat
    Ollama->>AIEngine: SVG code
    AIEngine->>AIEngine: Extract & validate
    AIEngine->>User: Clean SVG
```

---

## 🔄 Data Flow

### Complete Pipeline Flow

```mermaid
sequenceDiagram
    participant User
    participant Pipeline
    participant Preprocessor
    participant Router
    participant Vectorizer
    participant QAGate
    participant RetryAgent
    
    User->>Pipeline: process(image)
    Pipeline->>Preprocessor: enhance(image)
    Preprocessor-->>Pipeline: enhanced_image
    
    Pipeline->>Router: select_backend(image)
    Router-->>Pipeline: backend_config
    
    loop Parameter Sweep
        Pipeline->>Vectorizer: generate_candidate(params)
        Vectorizer-->>Pipeline: svg_candidate
    end
    
    Pipeline->>QAGate: evaluate(candidates)
    
    alt Quality Passed
        QAGate-->>Pipeline: best_candidate
    else Quality Failed
        QAGate-->>RetryAgent: retry_needed
        RetryAgent->>Pipeline: new_params
    end
    
    Pipeline-->>User: result
```

---

## 📈 Performance Considerations

### GPU Acceleration

- RealESRGAN uses CUDA when available
- Falls back to CPU gracefully
- Model loaded lazily on first use

### Memory Management

- Image buffers released after processing
- Temporary files cleaned up
- Candidate limit prevents memory overflow

### Parallelization Opportunities

- Candidate generation (future)
- Multi-resolution QA checks
- Batch processing

---

## 🔧 Extension Points

### Adding New Backends

1. Create wrapper in `vectorization/`
2. Register in `router.py`
3. Add parameter ranges to `candidate_generator.py`

### Custom Quality Metrics

1. Implement in `quality/`
2. Add to `qa_gate.py` evaluation
3. Configure weights and thresholds

### New Preprocessing Filters

1. Add function to `enhanced_filters.py`
2. Integrate into `core_processor.py`
3. Expose through Gradio UI if needed

---

## 📝 Configuration Reference

See `pyproject.toml` for dependency versions:

```toml
[project]
name = "icongenerator"
version = "0.2.0"
requires-python = ">=3.12"
```

Key dependencies:
- `vtracer` - Core vectorization
- `realesrgan` - AI upscaling
- `gradio` - Web UI
- `ollama` - AI integration
- `opencv-python` - Image processing
- `scikit-learn` - K-Means clustering
