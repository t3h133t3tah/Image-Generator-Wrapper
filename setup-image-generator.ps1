# Setup image-generator-wrapper
# Run as: powershell -ExecutionPolicy Bypass -File setup-image-generator.ps1

Write-Host "==================================" -ForegroundColor Cyan
Write-Host "Image Generator Wrapper Setup" -ForegroundColor Cyan
Write-Host "==================================" -ForegroundColor Cyan
Write-Host ""

# Check Python
Write-Host "[1/4] Checking Python..." -ForegroundColor Yellow
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Host "Error: Python not found. Please install Python 3.10+" -ForegroundColor Red
    exit 1
}
Write-Host "Python found: $($python.Source)" -ForegroundColor Green

# Check if ComfyUI exists
Write-Host "[2/4] Checking ComfyUI..." -ForegroundColor Yellow
if (-not (Test-Path "ComfyUI")) {
    Write-Host "ComfyUI not found. Cloning from GitHub..." -ForegroundColor Yellow
    git clone https://github.com/comfyanonymous/ComfyUI.git
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Error cloning ComfyUI. Please install manually." -ForegroundColor Red
        exit 1
    }
}

# Check requirements.txt
Write-Host "[3/4] Installing dependencies..." -ForegroundColor Yellow
if (Test-Path "requirements.txt") {
    Write-Host "Installing from requirements.txt..." -ForegroundColor Cyan
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
} else {
    Write-Host "Error: requirements.txt not found" -ForegroundColor Red
    exit 1
}

# Verify S: drive paths
Write-Host "[4/4] Verifying S: drive paths..." -ForegroundColor Yellow
$sdxlPath = "S:\models\sdxl"
if (Test-Path $sdxlPath) {
    Write-Host "SDXL model directory exists: $sdxlPath" -ForegroundColor Green
} else {
    Write-Host "Warning: SDXL model directory not found at $sdxlPath" -ForegroundColor Yellow
    Write-Host "Please run migrate_models.py or download SDXL models to $sdxlPath" -ForegroundColor Yellow
}

# Verify output directory
$outputPath = "S:\model_outputs\image_generator_outputs"
if (-not (Test-Path $outputPath)) {
    New-Item -ItemType Directory -Path $outputPath | Out-Null
    Write-Host "Created output directory: $outputPath" -ForegroundColor Green
}

# Check for model files
Write-Host "Checking model files..." -ForegroundColor Yellow
$baseModel = "S:\models\sdxl\sd_xl_base_1.0.safetensors"
$refinerModel = "S:\models\sdxl\sd_xl_refiner_1.0.safetensors"

if (Test-Path $baseModel) {
    Write-Host "SDXL Base model found" -ForegroundColor Green
} else {
    Write-Host "Warning: SDXL Base model not found at $baseModel" -ForegroundColor Yellow
    Write-Host "Download from: https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0" -ForegroundColor Yellow
}

if (Test-Path $refinerModel) {
    Write-Host "SDXL Refiner model found" -ForegroundColor Green
} else {
    Write-Host "Warning: SDXL Refiner model not found at $refinerModel" -ForegroundColor Yellow
    Write-Host "Download from: https://huggingface.co/stabilityai/stable-diffusion-xl-refiner-1.0" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "==================================" -ForegroundColor Cyan
Write-Host "Setup complete!" -ForegroundColor Green
Write-Host "==================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "To start the generator, run:" -ForegroundColor White
Write-Host "  python main.py --prompt \"your prompt here\"" -ForegroundColor Cyan
Write-Host ""
Write-Host "Note: ComfyUI server will start automatically during generation" -ForegroundColor Yellow
Write-Host "      Server runs on http://127.0.0.1:8188" -ForegroundColor Cyan
Write-Host ""
