# ClipDock installer — run this in PowerShell:
#   iwr -useb https://raw.githubusercontent.com/prakash535/clipdock/master/install.ps1 | iex

$repo    = "prakash535/clipdock"
$name    = "ClipDock"
$exe     = "$name.exe"
$install = "$env:LOCALAPPDATA\$name"

Write-Host ""
Write-Host "  ClipDock Installer" -ForegroundColor Cyan
Write-Host "  ==================" -ForegroundColor Cyan
Write-Host ""

# Fetch latest release download URL
Write-Host "  Fetching latest release..." -ForegroundColor DarkGray
try {
    $release = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest"
    $asset   = $release.assets | Where-Object { $_.name -eq $exe } | Select-Object -First 1
    if (-not $asset) { throw "No $exe found in latest release." }
    $url     = $asset.browser_download_url
    $version = $release.tag_name
} catch {
    Write-Host "  ERROR: $_" -ForegroundColor Red
    exit 1
}

Write-Host "  Installing $name $version..." -ForegroundColor White

# Create install dir
New-Item -ItemType Directory -Force -Path $install | Out-Null
$dest = Join-Path $install $exe

# Download
Write-Host "  Downloading from GitHub releases..." -ForegroundColor DarkGray
Invoke-WebRequest -Uri $url -OutFile $dest -UseBasicParsing

# Add to PATH for this user (if not already there)
$userPath = [Environment]::GetEnvironmentVariable("PATH", "User")
if ($userPath -notlike "*$install*") {
    [Environment]::SetEnvironmentVariable("PATH", "$userPath;$install", "User")
    Write-Host "  Added $install to your PATH." -ForegroundColor DarkGray
}

Write-Host ""
Write-Host "  Done!  Run: clipdock" -ForegroundColor Green
Write-Host "  Or open: $dest" -ForegroundColor DarkGray
Write-Host ""

# Optionally launch now
$launch = Read-Host "  Launch ClipDock now? [Y/n]"
if ($launch -ne 'n' -and $launch -ne 'N') {
    Start-Process $dest
}
