# Installe ce qui manque, uniquement dans ce dossier, construit l'interface et crée le raccourci du Bureau.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'Node.js manque : winget install OpenJS.NodeJS.LTS' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Write-Host 'ffmpeg manque (miniatures) : winget install Gyan.FFmpeg' }
$env:UV_CACHE_DIR = "$root\.tools\cache"; $env:UV_PYTHON_INSTALL_DIR = "$root\.tools\python"; $env:UV_NO_CONFIG = '1'
$uv = "$root\.tools\uv\bin\uv.exe"
if (-not (Test-Path $uv)) { python -m pip --isolated install -q --index-url https://pypi.org/simple --target "$root\.tools\uv" uv; if ($LASTEXITCODE) { throw 'uv non installé' } }
if (-not (Test-Path "$root\.venv\Scripts\pythonw.exe")) {
  & $uv python install 3.12 --no-bin --no-registry; if ($LASTEXITCODE) { throw 'Python 3.12 non installé' }
  & $uv venv -p 3.12 --managed-python .venv; if ($LASTEXITCODE) { throw 'Environnement Python non créé' }
}
& $uv pip install -p .venv --default-index https://pypi.org/simple -r requirements.txt; if ($LASTEXITCODE) { throw 'Modules Python non installés' }
Push-Location frontend
try { npm ci --no-fund --no-audit; if ($LASTEXITCODE) { throw 'Modules interface non installés' }; npm run build; if ($LASTEXITCODE) { throw 'Interface non construite' } } finally { Pop-Location }
& "$PSScriptRoot\raccourci.ps1"
Write-Host 'Studio est prêt : double-cliquez sur Studio, sur le Bureau.'
