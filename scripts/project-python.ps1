# Apply the project environment for this command, without activating a shell.
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
if ([IO.Path]::GetPathRoot($ProjectRoot) -ine 'D:\') {
    throw "PSMart_CV must be on D: (found $ProjectRoot)"
}

function Get-ProjectPath([string]$RelativePath) {
    $currentPath = $ProjectRoot
    foreach ($part in ($RelativePath -split '/')) {
        $currentPath = Join-Path $currentPath $part
        if ((Test-Path -LiteralPath $currentPath) -and
            ((Get-Item -LiteralPath $currentPath -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Reparse point is not allowed for this project path: $currentPath"
        }
    }
    return $currentPath
}

if ((Get-Item -LiteralPath $ProjectRoot -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw "Project root must be a real directory: $ProjectRoot"
}

$projectPaths = @{
    PIP_CACHE_DIR = '.cache/pip'
    TORCH_HOME = '.cache/torch'
    HF_HOME = '.cache/huggingface'
    HF_HUB_CACHE = '.cache/huggingface/hub'
    HF_DATASETS_CACHE = '.cache/huggingface/datasets'
    HF_ASSETS_CACHE = '.cache/huggingface/assets'
    HF_XET_CACHE = '.cache/huggingface/xet'
    HF_TOKEN_PATH = '.cache/huggingface/token'
    YOLO_CONFIG_DIR = '.config/ultralytics'
    MPLCONFIGDIR = '.config/matplotlib'
    TEMP = '.cache/tmp'
    TMP = '.cache/tmp'
    TMPDIR = '.cache/tmp'
}
$projectEnvironment = @{
    SHELF_PROJECT_ROOT = $ProjectRoot
    PYTHONNOUSERSITE = '1'
    PIP_REQUIRE_VIRTUALENV = 'true'
    PIP_CONFIG_FILE = 'nul'
    PIP_DISABLE_PIP_VERSION_CHECK = '1'
    PYTHONHOME = $null
    PYTHONPATH = $null
    PYTHONUSERBASE = $null
    PYTHONPYCACHEPREFIX = $null
}
foreach ($variable in $projectPaths.Keys) {
    $target = Get-ProjectPath $projectPaths[$variable]
    $directory = if ($variable -eq 'HF_TOKEN_PATH') { Split-Path -Parent $target } else { $target }
    [IO.Directory]::CreateDirectory($directory) | Out-Null
    $projectEnvironment[$variable] = $target
}
# Ignore inherited pip options that could redirect package installs or cache.
foreach ($item in (Get-ChildItem Env:PIP_* -ErrorAction SilentlyContinue)) {
    if (-not $projectEnvironment.ContainsKey($item.Name)) { $projectEnvironment[$item.Name] = $null }
}

$previousEnvironment = @{}
Push-Location -LiteralPath $ProjectRoot
try {
    foreach ($variable in $projectEnvironment.Keys) {
        $previousEnvironment[$variable] = [Environment]::GetEnvironmentVariable($variable, 'Process')
        [Environment]::SetEnvironmentVariable($variable, $projectEnvironment[$variable], 'Process')
    }

    $projectPython = Get-ProjectPath '.venv/Scripts/python.exe'
    if ($args.Count -eq 2 -and $args[0] -eq '--create-venv') {
        $venvPath = Get-ProjectPath '.venv'
        if (Test-Path -LiteralPath $venvPath) { throw "Refusing to overwrite $venvPath" }
        $basePython = (Resolve-Path -LiteralPath $args[1]).ProviderPath
        & $basePython -I -c 'import sys; sys.exit(sys.prefix != sys.base_prefix)'
        if ($LASTEXITCODE -ne 0) { throw 'Choose a base Python installation, not an existing venv.' }
        & $basePython -I -m venv $venvPath
    } else {
        if (-not (Test-Path -LiteralPath $projectPython -PathType Leaf)) { throw "Project Python not found: $projectPython" }
        & $projectPython @args
    }
    $projectExitCode = $LASTEXITCODE
} finally {
    foreach ($variable in $previousEnvironment.Keys) {
        [Environment]::SetEnvironmentVariable($variable, $previousEnvironment[$variable], 'Process')
    }
    Pop-Location
}
exit $projectExitCode
