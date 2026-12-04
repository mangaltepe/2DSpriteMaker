# PixelAsset MCP local test setup for Windows PowerShell / Docker Desktop.
# Run from the repository root. Requires Docker and the selected authenticated CLI.
param(
    [ValidateSet("codex","claude")][string]$Client = "codex",
    [string]$Output = (Join-Path $HOME "PixelAssetOutput"),
    [string]$Image = "pixelasset-mcp:1.0.0-rc.1",
    [switch]$Build
)
$ErrorActionPreference = "Stop"
Get-Command docker -ErrorAction Stop | Out-Null
Get-Command $Client -ErrorAction Stop | Out-Null
docker info --format "{{.OSType}}" | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Start Docker Desktop (Linux containers) first." }
if ($Build) {
    docker build -f Dockerfile.mcp -t $Image .
    if ($LASTEXITCODE -ne 0) { throw "Image build failed." }
}
docker image inspect $Image | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Image not found; use -Build or docker load first." }
New-Item -ItemType Directory -Force -Path $Output | Out-Null
$Output = (Resolve-Path -LiteralPath $Output).Path
if ($Output.Contains(",")) { throw "Choose a folder without commas." }
$dockerArgs = @("run","--rm","-i","--network","none","--read-only","--tmpfs","/tmp","--cap-drop","ALL","--security-opt","no-new-privileges","--mount","type=bind,source=$Output,target=/assets",$Image)
# Do not overwrite existing MCP configuration; the CLI reports a duplicate name.
if ($Client -eq "codex") {
    & codex mcp add pixelasset -- docker @dockerArgs
} else {
    & claude mcp add --transport stdio pixelasset -- docker @dockerArgs
}
if ($LASTEXITCODE -ne 0) { throw "MCP registration failed. If pixelasset already exists, inspect/remove that entry first." }
& $Client mcp list
Write-Host "PixelAsset workspace: $Output"
