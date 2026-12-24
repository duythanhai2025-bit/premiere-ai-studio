$ErrorActionPreference = 'Stop'
$mmaudioDir = Join-Path $PSScriptRoot "tools\MMAudio"
$venvDir = Join-Path $mmaudioDir ".venv"
$py = if ($env:PYTHON_EXE) { $env:PYTHON_EXE } else { (Get-Command python -ErrorAction Stop).Source }

New-Item -ItemType Directory -Force -Path (Split-Path $mmaudioDir -Parent) | Out-Null

if (-not (Test-Path "$mmaudioDir\demo.py")) {
  git clone --depth 1 https://github.com/hkchengrex/MMAudio.git $mmaudioDir
}

if (-not (Test-Path "$venvDir\Scripts\python.exe")) {
  Write-Host "Creating isolated venv for MMAudio at $venvDir ..."
  & $py -m venv $venvDir
}

$vpy = Join-Path $venvDir "Scripts\python.exe"
$vpip = Join-Path $venvDir "Scripts\pip.exe"

Write-Host "Installing MMAudio inference dependencies..."
& $vpy -m pip install --upgrade pip
& $vpip install "numpy<2.1" huggingface_hub pillow opencv-python scipy tqdm einops hydra-core requests torchdiffeq librosa nitrous-ema hydra_colorlog "tensordict==0.7.2" colorlog open_clip_torch av timm python-dotenv tensorboard gitpython

Write-Host "Installing PyTorch CUDA + torchvision + torchaudio..."
& $vpip install --force-reinstall --no-deps torch==2.6.0+cu124 torchvision==0.21.0+cu124 torchaudio==2.6.0+cu124 --index-url https://download.pytorch.org/whl/cu124

Write-Host "Installing mmaudio package (editable, no-deps)..."
Push-Location $mmaudioDir
& $vpip install --no-deps -e .
Pop-Location

Write-Host "Verifying MMAudio CUDA environment..."
& $vpy -c "import torch, torchvision, torchaudio, mmaudio; print('MMAudio READY! torch=', torch.__version__, 'cuda=', torch.cuda.is_available())"
