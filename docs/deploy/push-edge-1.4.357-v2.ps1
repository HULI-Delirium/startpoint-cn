# StarPoint CN - push edge 1.4.357 (GERALD MOON NERF) - v2, text splice
# v2 does NOT rebuild the manifest with ConvertTo-Json; it splices the new entry
# into the raw text so every existing byte stays untouched.
param(
  [string]$Root = "",
  [switch]$Restart,
  [switch]$DryRun
)
$ErrorActionPreference = "Stop"

$ZipName = "pinball-1.4.356-1.4.357-1-gerald-moon-nerf-prod.zip"
$ZipSha256 = "9fc301d2dee662db189ad50c2b76e7a4a5c732647217727e49961219b4fa0792"
$EntryJson = @'
{
  "id": "gerald-moon-nerf-1.4.357",
  "type": "patch",
  "name": "光杰拉德月耀一闪：当前生命5%→2.5%，移除+1%叠加与<5%斩杀",
  "description": "white_wolf_gerald lv1/lv2 skill DSL：条件攻击(5%,每发动+1%,<5%击败) 替换为固定当前生命2.5%比例伤害。仅数据，无客户端改动。",
  "version": "1.4.357",
  "depends_on": "1.4.356",
  "enabled": true,
  "archive": "pinball-1.4.356-1.4.357-1-gerald-moon-nerf-prod.zip",
  "archive_size": 3695,
  "chain": [
    "pinball-1.4.356-1.4.357-1-gerald-moon-nerf-prod.zip"
  ],
  "files": [
    "production/upload/03/d2cf46a0dce90bf3ae48fd6ec833e401337991",
    "production/upload/47/98be368c8a6fda2bb10efe13ec03044745e966"
  ],
  "archive_integrity": [
    {
      "name": "pinball-1.4.356-1.4.357-1-gerald-moon-nerf-prod.zip",
      "size": 3695,
      "sha256": "9fc301d2dee662db189ad50c2b76e7a4a5c732647217727e49961219b4fa0792",
      "members": 2,
      "files": [
        "production/upload/03/d2cf46a0dce90bf3ae48fd6ec833e401337991",
        "production/upload/47/98be368c8a6fda2bb10efe13ec03044745e966"
      ]
    }
  ],
  "created_at": "2026-11-15"
}
'@
$ZipBase64 = @'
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
'@

function Find-ServerRoot {
  if ($Root) { return (Resolve-Path -LiteralPath $Root).Path }
  $candidates = @()
  foreach ($d in @("C:\", "D:\", "E:\")) {
    if (-not (Test-Path -LiteralPath $d)) { continue }
    $candidates += Get-ChildItem -LiteralPath $d -Directory -ErrorAction SilentlyContinue |
      ForEach-Object { Join-Path $_.FullName "assets\asset-patch\manifest.json" }
  }
  $candidates += Join-Path $PSScriptRoot "assets\asset-patch\manifest.json"
  $hits = $candidates | Where-Object { Test-Path -LiteralPath $_ } | ForEach-Object {
    (Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $_)))
  } | Select-Object -Unique
  if ($hits.Count -eq 1) { return $hits[0] }
  if ($hits.Count -eq 0) { throw "No server root found. Pass -Root <dir>." }
  throw "Multiple candidates found, pass -Root explicitly: $($hits -join '; ')"
}

function Find-PatchesArrayEnd([string]$text) {
  $key = '"patches"'
  $k = $text.IndexOf($key)
  if ($k -lt 0) { throw 'key "patches" not found in manifest' }
  $open = $text.IndexOf('[', $k)
  if ($open -lt 0) { throw 'patches array open bracket not found' }
  $inString = $false; $escaped = $false; $depth = 0
  for ($i = $open; $i -lt $text.Length; $i++) {
    $c = $text[$i]
    if ($inString) {
      if ($escaped) { $escaped = $false }
      elseif ($c -eq '\') { $escaped = $true }
      elseif ($c -eq '"') { $inString = $false }
      continue
    }
    if ($c -eq '"') { $inString = $true; continue }
    if ($c -eq '[' -or $c -eq '{') { $depth++; continue }
    if ($c -eq ']' -or $c -eq '}') {
      $depth--
      if ($depth -eq 0) { return $i }
    }
  }
  throw 'patches array end not found (unbalanced brackets)'
}

$serverRoot = Find-ServerRoot
$patchDir = Join-Path $serverRoot "assets\asset-patch"
$activeDir = Join-Path $patchDir "active"
$manifestPath = Join-Path $patchDir "manifest.json"
Write-Host "server root : $serverRoot"
Write-Host "manifest    : $manifestPath"

$text = [System.IO.File]::ReadAllText($manifestPath, [System.Text.Encoding]::UTF8)
$manifest = $text | ConvertFrom-Json
$entry = $EntryJson | ConvertFrom-Json
$version = [string]$entry.version
$allVersions = @($manifest.patches | ForEach-Object { [string]$_.version } | Where-Object { $_ -match '^\d+\.\d+\.\d+$' })
$tail = ($allVersions | Sort-Object { [version]$_ } | Select-Object -Last 1)
Write-Host "cdn_version : $($manifest.cdn_version)   chain tail: $tail"

$existing = @($manifest.patches | Where-Object { [string]$_.version -eq $version })
if ($existing.Count -gt 0) {
  Write-Host "edge $version already registered (id=$($existing[0].id)) - nothing to add" -ForegroundColor Green
  return
}
if ($tail -ne [string]$entry.depends_on) {
  throw "chain tail on this server is $tail but this edge expects depends_on $($entry.depends_on). Refusing to write."
}

$zipBytes = [Convert]::FromBase64String(($ZipBase64 -replace "\s", ""))
$ms = New-Object System.IO.MemoryStream(,$zipBytes)
$hash = (Get-FileHash -InputStream $ms -Algorithm SHA256).Hash.ToLower()
if ($hash -ne $ZipSha256) { throw "embedded zip sha256 mismatch: $hash" }
Write-Host "zip         : $ZipName ($($zipBytes.Length) bytes, sha256 ok)"

$end = Find-PatchesArrayEnd $text
$before = $text.Substring(0, $end).TrimEnd()
if ($before.EndsWith("[")) {
  $newText = $text.Substring(0, $end) + ($EntryJson -replace "(?m)^", "  ") + "`r`n  ]" + $text.Substring($end + 1)
} else {
  $newText = $before + ",`r`n" + ($EntryJson -replace "(?m)^", "  ") + "`r`n  ]" + $text.Substring($end + 1)
}

if ($DryRun) {
  Write-Host "[dry-run] would splice edge $version (depends_on $($entry.depends_on)) and write $ZipName"
  return
}

$tempPath = "$manifestPath.new"
[System.IO.File]::WriteAllText($tempPath, $newText, (New-Object System.Text.UTF8Encoding($false)))
$check = [System.IO.File]::ReadAllText($tempPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$ok = @($check.patches | Where-Object { [string]$_.version -eq $version })
if ($ok.Count -ne 1) { Remove-Item -LiteralPath $tempPath -Force; throw "new manifest failed verification" }

$backup = "$manifestPath.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"
Copy-Item -LiteralPath $manifestPath -Destination $backup
Move-Item -LiteralPath $tempPath -Destination $manifestPath -Force
Write-Host "backup      : $backup"
Write-Host "manifest    : spliced edge $version (verified)"

if (-not (Test-Path -LiteralPath $activeDir)) { New-Item -ItemType Directory -Path $activeDir | Out-Null }
$zipPath = Join-Path $activeDir $ZipName
[System.IO.File]::WriteAllBytes($zipPath, $zipBytes)
Write-Host "zip written : $zipPath"

if ($Restart) {
  $restart = Join-Path $serverRoot "restart-cn.bat"
  if (-not (Test-Path -LiteralPath $restart)) { throw "restart-cn.bat not found" }
  & cmd.exe /c "`"$restart`" -Yes -NoPause"
  if ($LASTEXITCODE -ne 0) { throw "restart-cn.bat failed with $LASTEXITCODE" }
} else {
  Write-Host "Next: restart the server (restart-cn.bat)."
}
Write-Host "Done. New edge version: $version"
