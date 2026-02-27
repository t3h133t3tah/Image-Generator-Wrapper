# image-generator-wrapper

A CLI-based SDXL image generator using ComfyUI in headless mode with S: drive paths.

## Features

- ✅ Text-to-image generation with SDXL 1.0
- ✅ CLI interface with customizable parameters
- ✅ Negative prompt support
- ✅ Karras scheduler (and others)
- ✅ Seed control with progress bar and ETA
- ✅ Auto-adjusted resolution (targets ~1MP for SDXL)
- ✅ Error logging for debugging
- ✅ Workflow JSON export

## Installation

### Prerequisites
- Python 3.10+
- PyTorch with CUDA support (for GPU acceleration)
- NVIDIA GPU with at least 4GB VRAM (8GB+ recommended for SDXL)
- S: drive mounted with SDXL models

### Setup

1. **Clone or download this repository**

2. **Install dependencies:**
   ```bash
   cd image-generator-wrapper
   pip install -r requirements.txt
   ```

   **Note:** On Windows, you may need to use `python -m pip install` if `pip` is not in your PATH, or run from PowerShell/CMD with `py` command.

3. **Install ComfyUI:**
   ```bash
   git clone https://github.com/comfyanonymous/ComfyUI.git
   cd ComfyUI
   pip install -r requirements.txt
   cd ..
   ```

4. **Or use the setup script:**
   ```powershell
   .\setup-image-generator.ps1
   ```

## Usage

### Basic Usage

```bash
python main.py --prompt "a futuristic city at sunset"
```

Or on Windows (if needed):
```bash
py main.py --prompt "a futuristic city at sunset"
```

### Full Options

```bash
python main.py \
  --prompt "portrait of a woman in cyberpunk city" \
  --negative-prompt "blur, low quality, distorted, watermark" \
  --width 1024 \
  --height 1024 \
  --steps 30 \
  --cfg 8.0 \
  --seed 42 \
  --scheduler karras \
  --output outputs/my-image.png
```

Or with `py` on Windows:
```bash
py main.py -p "portrait of a woman" --steps 40
```

### Command Line Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--prompt`, `-p` | *required* | Positive prompt for image generation |
| `--negative-prompt`, `-n` | `""` | Negative prompt (optional) |
| `--width`, `-w` | `1024` | Image width (multiple of 8) |
| `--height`, `-H` | `1024` | Image height (multiple of 8) |
| `--steps`, `-s` | `30` | Number of inference steps |
| `--cfg`, `-c` | `8.0` | CFG scale (guidance strength) |
| `--seed`, `-S` | `42` | Random seed for reproducibility |
| `--scheduler` | `karras` | Scheduler algorithm (karras, exponential, etc.) |
| `--output`, `-o` | auto | Output file path |
| `--host` | `127.0.0.1` | ComfyUI server host |
| `--port` | `8188` | ComfyUI server port |
| `--comfy-dir` | auto | ComfyUI directory path |

## Project Structure

```
image-generator-wrapper/
├── main.py                    # CLI entry point
├── comfy_runner.py           # ComfyUI server management
├── workflow_builder.py       # Programmatic workflow construction
├── generator.py              # High-level generation API
├── progress_monitor.py       # Monitoring utilities
├── requirements.txt          # Python dependencies
├── setup-image-generator.ps1 # Setup script
├── outputs/                  # Generated images directory
└── README.md
```

## S: Drive Configuration

The generator expects models and outputs to be on S: drive:
- Models: `S:\models\sdxl\`
- Outputs: `S:\model_outputs\image_generator_outputs\`

## License

MIT License
