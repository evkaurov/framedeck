# Copies FrameDeck into the Cinema 4D 2027 profile. Nothing else is touched.
param([string]$MaxonFolder = (Join-Path $env:APPDATA 'Maxon'))
$ErrorActionPreference = 'Stop'
$profiles = @(Get-ChildItem -LiteralPath $MaxonFolder -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '^Maxon Cinema 4D 2027_[0-9A-F]{8}$' })
if (-not $profiles) { throw 'Cinema 4D 2027 settings folder not found. Start Cinema 4D once and try again.' }
if (Get-Process -Name 'Cinema 4D' -ErrorAction SilentlyContinue) { throw 'Close Cinema 4D first.' }
$source = Join-Path $PSScriptRoot 'FrameDeck'
$files = @(Get-ChildItem -LiteralPath $source -File |
    Where-Object { $_.Name -match '^fd_\w+\.py$' -or $_.Name -in 'fd_symbols.png', 'FrameDeck.pyp' })
if ($files.Count -lt 17) { throw 'Some plugin files are missing. Unpack the whole archive and try again.' }
foreach ($folder in $profiles) {
    $dest = Join-Path $folder.FullName 'plugins\FrameDeck'
    if (-not (Test-Path -LiteralPath $dest)) { New-Item -ItemType Directory -Path $dest | Out-Null }
    if ((Get-Item -LiteralPath $dest).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected link: $dest" }
    foreach ($file in $files) {
        $output = Join-Path $dest $file.Name
        Copy-Item -LiteralPath $file.FullName -Destination $output -Force
        if ((Get-FileHash -LiteralPath $file.FullName).Hash -ne (Get-FileHash -LiteralPath $output).Hash) { throw "File mismatch: $output" }
    }
    Write-Output "Copied $($files.Count) files to $dest"
}
