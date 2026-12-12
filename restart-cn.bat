@echo off
rem =====================================================================
rem  StarPoint CN - one click server restart (launcher only)
rem
rem  This batch part is deliberately pure ASCII. Do not add non-ASCII
rem  characters here: cmd.exe counts bytes with the console code page and
rem  a UTF-8 Chinese comment in this section can make it re-read the file
rem  from the wrong offset (symptom: endless "not a command" errors).
rem  All Chinese lives in the PowerShell part below the marker line and is
rem  written out as UTF-8 with BOM, so the code page cannot break it.
rem
rem  Usage: double click = restart. Command line:
rem    restart-cn.bat -Status            status only, changes nothing
rem    restart-cn.bat -Yes               skip the YES confirmation
rem    restart-cn.bat -Yes -NoPause      no pause at the end
rem =====================================================================
setlocal EnableExtensions
title StarPoint CN - Restart Server
color 0B
set "SP_SELF_BAT=%~f0"
set "SP_TMP=%TEMP%\sp-restart-%RANDOM%%RANDOM%.ps1"

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$m='#__PS'+'_TAIL__'; $c=Get-Content -LiteralPath $env:SP_SELF_BAT -Encoding UTF8; $i=[array]::IndexOf($c,$m); if($i -lt 0){ Write-Host 'launcher: marker missing in bat file'; exit 3 }; $c[($i+1)..($c.Count-1)] | Set-Content -LiteralPath $env:SP_TMP -Encoding UTF8; exit 0"

if errorlevel 1 goto sp_launcher_failed

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SP_TMP%" %*
set "SP_RC=%errorlevel%"
del "%SP_TMP%" >nul 2>&1
exit /b %SP_RC%

:sp_launcher_failed
echo.
echo [launcher] failed to extract the PowerShell part of this file.
echo [launcher] if this repeats, report the window title and the first 3 lines.
pause
exit /b 1

#__PS_TAIL__
# StarPoint CN server restart helper (extracted from restart-cn.bat)
[CmdletBinding()]
param(
    [switch]$Status,
    [switch]$Yes,
    [switch]$NoPause,
    [switch]$ForceOnlyStop
)

# Console display: force UTF-8 so the Chinese text in this script is readable
# on servers whose console code page is 936. No effect on server behaviour.
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8; $null = & chcp.com 65001 2>$null } catch {}

$ErrorActionPreference = 'Continue'
$script:Fail = $false

function Write-Step([string]$text) { Write-Host ''; Write-Host $text -ForegroundColor Cyan }
function Write-Info([string]$text) { Write-Host $text }
function Write-Ok([string]$text) { Write-Host $text -ForegroundColor Green }
function Write-Warn2([string]$text) { Write-Host $text -ForegroundColor Yellow }
function Write-Bad([string]$text) { Write-Host $text -ForegroundColor Red }

function Get-ListeningPid([int]$port) {
    $listeners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
    if ($listeners.Count -gt 0) { return [int]$listeners[0].OwningProcess }
    return 0
}

function Get-PortFromEnv([string]$root) {
    $port = 8001
    $envFile = Join-Path $root '.env'
    if (Test-Path -LiteralPath $envFile) {
        $m = Select-String -LiteralPath $envFile -Pattern '^\s*CN_LISTEN_PORT\s*=\s*(\d+)' -List
        if ($m) { $port = [int]$m.Matches[0].Groups[1].Value }
    }
    return $port
}

# ---------------------------------------------------------------- banner
Write-Host '============================================================' -ForegroundColor DarkCyan
Write-Host '  StarPoint CN  服务器重启' -ForegroundColor White
Write-Host ("  时间：" + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')) -ForegroundColor DarkGray
Write-Host '============================================================' -ForegroundColor DarkCyan

$batDir = Split-Path -Parent $env:SP_SELF_BAT
$cfgFile = Join-Path $batDir 'restart-target.txt'

# ------------------------------------------------------- 1. project dir
$root = $null
if (Test-Path -LiteralPath $cfgFile) {
    $saved = Get-Content -LiteralPath $cfgFile -TotalCount 1 -ErrorAction SilentlyContinue
    if ($saved) {
        $saved = $saved.Trim().Trim('"').TrimEnd('\')
        if (Test-Path -LiteralPath (Join-Path $saved 'out\cn-server.js')) { $root = $saved }
    }
}
if (-not $root -and (Test-Path -LiteralPath (Join-Path $batDir 'out\cn-server.js'))) {
    $root = $batDir.TrimEnd('\')
}
if (-not $root) {
    # bat 被放在服务端目录里面（任意层级）时，向上找 4 层
    $probe = $batDir
    for ($k = 0; $k -lt 4 -and -not $root; $k++) {
        if (Test-Path -LiteralPath (Join-Path $probe 'out\cn-server.js')) { $root = $probe.TrimEnd('\') }
        $probe = Split-Path -Parent $probe
        if (-not $probe) { break }
    }
}
if (-not $root) {
    foreach ($cand in @('D:\sp\app', 'D:\sp', 'D:\startpoint-cn', 'C:\sp\app', 'C:\startpoint-cn', 'D:\app', 'D:\StarPoint-CN')) {
        if (Test-Path -LiteralPath (Join-Path $cand 'out\cn-server.js')) { $root = $cand; break }
    }
}
if (-not $root -and [Console]::IsInputRedirected) {
    Write-Bad ''
    Write-Bad '[中止] 没找到服务端目录，而且当前不是交互窗口（没法让你输入路径）。'
    Write-Info '  办法一：把本文件放进服务端目录里再运行（会自动识别）。'
    Write-Info '  办法二：在同目录新建 restart-target.txt，第一行写服务端目录（如 D:\sp\app）。'
    exit 1
}

$emptyTries = 0
while (-not $root) {
    Write-Host ''
    Write-Host '没有找到服务器目录（含 out\cn-server.js 的那个文件夹）。' -ForegroundColor Yellow
    Write-Host '请在资源管理器里打开它，把文件夹拖进本窗口（会自动带出完整路径），再回车。'
    Write-Host '填对一次就会记在同目录的 restart-target.txt 里，以后不用再填。'
    $answer = Read-Host '服务器目录'
    if (-not $answer) {
        $emptyTries++
        if ($emptyTries -ge 3) { Write-Bad '[中止] 连续 3 次没有输入目录。'; exit 1 }
        continue
    }
    $emptyTries = 0
    $answer = $answer.Trim().Trim('"').TrimEnd('\')
    if (Test-Path -LiteralPath (Join-Path $answer 'out\cn-server.js')) {
        $root = $answer
        Set-Content -LiteralPath $cfgFile -Value $root -Encoding UTF8
        Write-Info "已记住目录：$root"
    } else {
        Write-Bad "这个路径下没有 out\cn-server.js：$answer"
    }
}

Write-Info "服务器目录：$root"

if (-not (Test-Path -LiteralPath (Join-Path $root '.env'))) {
    Write-Bad ''
    Write-Bad "[中止] 缺少 $root\.env（服务端配置）。"
    Write-Bad '       如果目录没错，说明这台机器不是运行中的服务器，或 .env 被误删。'
    if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
    exit 1
}
if (Test-Path -LiteralPath (Join-Path $root '.storage-maintenance\active.lock')) {
    Write-Bad ''
    Write-Bad '[中止] 检测到 .storage-maintenance\active.lock：有未完成的存储维护。'
    Write-Bad '       先按指导书收尾（maintain-cn-recover.bat / migrate-time-content.ps1 -Mode Recover），'
    Write-Bad '       不要在这里直接重启。'
    if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
    exit 1
}

# ------------------------------------------------------- 2. current state
$port = Get-PortFromEnv $root
$pid2 = Get-ListeningPid $port
$procName = '-'
$procPath = '-'
if ($pid2 -gt 0) {
    $proc = Get-Process -Id $pid2 -ErrorAction SilentlyContinue
    if ($proc) { $procName = $proc.ProcessName; try { $procPath = $proc.Path } catch { } }
}
$receiptFile = Join-Path $root '.logs\cn-server-current.json'
$receiptPid = 0
if (Test-Path -LiteralPath $receiptFile) {
    try { $receiptPid = [int](Get-Content -LiteralPath $receiptFile -Raw | ConvertFrom-Json).pid } catch { }
}

Write-Info ''
Write-Info "监听端口：$port"
if ($pid2 -gt 0) {
    Write-Ok  "当前状态：运行中（PID $pid2，$procName）"
    if ($receiptPid -gt 0) { Write-Info "启动回执：PID $receiptPid（.logs\cn-server-current.json）" } else { Write-Warn2 '启动回执：未找到（说明不是用 start-cn-production.bat 起的，优雅停服可能不可用）' }
} else {
    Write-Warn2 '当前状态：未在运行'
}

if ($Status) {
    if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
    exit 0
}

# ------------------------------------------------------- 3. confirm
Write-Info ''
Write-Warn2 '注意：重启会让所有在线玩家掉线一次（通常 20~60 秒恢复），不会丢档。'
Write-Warn2 '      重启前请先在群里或公告里说明。'
if (-not $Yes) {
    Write-Info ''
    $answer = Read-Host '确认重启请输入 YES 后回车（其它任意内容 = 取消）'
    if ($answer -cne 'YES') {
        Write-Info ''
        Write-Info '已取消，什么都没有改动。'
        if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
        exit 0
    }
}

$logDir = Join-Path $root '.logs'
$logFile = Join-Path $logDir 'restart-manual.log'
function Write-Log([string]$line) {
    try {
        if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
        Add-Content -LiteralPath $logFile -Value ("{0} {1} user={2} host={3} :: {4}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $line, $env:USERNAME, $env:COMPUTERNAME, $root) -Encoding UTF8
    } catch { }
}

# ------------------------------------------------------- 4. graceful stop
$stopScript = Join-Path $root 'scripts\stop-cn-logged.ps1'
$startScript = Join-Path $root 'scripts\start-cn-logged.ps1'

if ($pid2 -gt 0) {
    Write-Step '[1/3] 正在优雅停服（等存档、连接、日志收尾，最多 180 秒）...'
    if (-not (Test-Path -LiteralPath $stopScript)) {
        Write-Bad "[中止] 缺少 $stopScript"
        Write-Log 'ABORT missing stop script'
        if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
        exit 1
    }
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $stopScript
    $stopRc = $LASTEXITCODE
    if ($stopRc -ne 0) {
        Write-Bad ''
        Write-Bad "[停服失败] 优雅停服没有走通（退出码 $stopRc），原因见上面的原始报错。"
        Write-Bad '  常见原因：'
        Write-Bad '   - 服务不是用 start-cn-production.bat 起的（没有 .logs\cn-server-current.json）'
        Write-Bad '   - 当前登录的 Windows 账号不是启动服务的那个账号'
        Write-Bad '  不建议硬杀。确实卡死、且要强推时，输入 FORCE 强制结束监听端口的进程：'
        $force = Read-Host '输入 FORCE 强杀，直接回车取消'
        if ($force -cne 'FORCE') {
            Write-Info '已取消，没有强杀。'
            Write-Log 'stop failed, force declined'
            if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
            exit 1
        }
        $nowPid = Get-ListeningPid $port
        if ($nowPid -eq 0) {
            Write-Info '进程已经不在了，继续启动。'
        } else {
            $nowProc = Get-Process -Id $nowPid -ErrorAction SilentlyContinue
            if (-not $nowProc -or $nowProc.ProcessName -ne 'node') {
                Write-Bad "[中止] 监听端口的进程不是 node.exe（$nowPid / $($nowProc.ProcessName)），不硬杀。"
                Write-Log 'ABORT force refused, non-node listener'
                if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
                exit 1
            }
            Write-Warn2 "强制结束进程树 PID $nowPid ..."
            & taskkill.exe /F /T /PID $nowPid | Out-Null
            Start-Sleep -Seconds 3
            if ((Get-ListeningPid $port) -ne 0) {
                Write-Bad '[中止] 进程仍然占着端口，请人工处理或重启 Windows。'
                Write-Log 'ABORT force kill failed'
                if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
                exit 1
            }
            Write-Log "forced kill pid=$nowPid"
        }
    }
} else {
    Write-Info ''
    Write-Info '[1/3] 服务当前没在运行，跳过停服。'
}

# ------------------------------------------------------- 5. wait for port
Write-Step '[2/3] 等待端口释放...'
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline) {
    if ((Get-ListeningPid $port) -eq 0) { break }
    Start-Sleep -Milliseconds 500
}
if ((Get-ListeningPid $port) -ne 0) {
    Write-Bad "[中止] 端口 $port 60 秒内没有释放，先查是谁占着（netstat -ano ^| findstr :$port）。"
    Write-Log "ABORT port $port still busy"
    if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
    exit 1
}

# ------------------------------------------------------- 6. start
Write-Step '[3/3] 正在按正式模式启动...'
if (-not (Test-Path -LiteralPath $startScript)) {
    Write-Bad "[中止] 缺少 $startScript"
    Write-Log 'ABORT missing start script'
    if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
    exit 1
}
$envLevel = 'warn'
$dotEnvPath = Join-Path $root '.env'
if (Test-Path -LiteralPath $dotEnvPath) {
    $levelLine = Select-String -LiteralPath $dotEnvPath -Pattern '^\s*LOG_LEVEL\s*=' | Select-Object -Last 1
    if ($levelLine) { $envLevel = ($levelLine.Line -split '=', 2)[1].Trim().Trim('"').Trim("'") }
}
$env:LOG_LEVEL = $envLevel
Write-Step ("log level = {0}" -f $envLevel)
$env:GACHA_VERBOSE_LOGS = 'false'
$env:GAME_VERBOSE_LOGS = 'false'
Push-Location -LiteralPath $root
try {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $startScript -RetentionDays 7
    $startRc = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($startRc -ne 0) {
    Write-Bad ''
    Write-Bad "[启动失败] 服务没有起来（退出码 $startRc），上面是原始报错。常见几种："
    Write-Bad '  - Missing server configuration / Missing out\cn-server.js：目录不对或没构建'
    Write-Bad '  - Time/content deployment is incomplete：先按 docs/systems/time-content-deployment.md 收尾'
    Write-Bad '  - Node.js 24 with ABI 137 is required：Node 版本不对'
    Write-Bad "  - Port $port is already in use：还有别的进程占着端口"
    Write-Log "START FAILED rc=$startRc"
    if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
    exit 1
}

# ------------------------------------------------------- 7. self check
Write-Info ''
Write-Info '等待服务就绪并自检（最多 120 秒）...'
$deadline = (Get-Date).AddSeconds(120)
while ((Get-Date) -lt $deadline) {
    if ((Get-ListeningPid $port) -gt 0) { break }
    Start-Sleep -Seconds 1
}
$newPid = Get-ListeningPid $port
if ($newPid -eq 0) {
    Write-Bad ''
    Write-Bad '[自检失败] 120 秒内端口没有开始监听。看 .logs 下最新日志。'
    Write-Log 'SELFTEST FAIL port not listening'
    if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
    exit 1
}

$httpCode = ''
try {
    $resp = Invoke-WebRequest -Uri ("http://127.0.0.1:$port/admin") -UseBasicParsing -TimeoutSec 15
    $httpCode = [string][int]$resp.StatusCode
} catch {
    $errResp = $_.Exception.Response
    if ($errResp -ne $null) {
        try { $httpCode = [string][int]$errResp.StatusCode } catch { $httpCode = 'ERR:' + $_.Exception.Message }
    } else {
        $httpCode = 'ERR:' + $_.Exception.Message
    }
}

$newReceiptPid = 0
if (Test-Path -LiteralPath $receiptFile) {
    try { $newReceiptPid = [int](Get-Content -LiteralPath $receiptFile -Raw | ConvertFrom-Json).pid } catch { }
}
$logPath = '-'
if ($newReceiptPid -gt 0) {
    try { $logPath = (Get-Content -LiteralPath $receiptFile -Raw | ConvertFrom-Json).log } catch { }
}

Write-Host ''
Write-Host '============================================================' -ForegroundColor DarkCyan
if ($httpCode -match '^\d{3}$' -and [int]$httpCode -ge 200 -and [int]$httpCode -lt 500) {
    Write-Ok '  重启完成'
    Write-Ok  ("  PID=$newPid  端口=$port  后台HTTP=$httpCode")
    if ($logPath -ne '-') { Write-Info "  日志：$logPath" }
    Write-Info "  日志目录：$logDir"
    Write-Host '============================================================' -ForegroundColor DarkCyan
    Write-Log "OK pid=$newPid port=$port http=$httpCode"
    $code = 0
} else {
    Write-Warn2 '  服务进程已启动，但自检没通过'
    Write-Warn2 ("  PID=$newPid  端口=$port  后台HTTP=$httpCode")
    if ($logPath -ne '-') { Write-Info "  日志：$logPath" }
    Write-Host '============================================================' -ForegroundColor DarkCyan
    Write-Log "WARN pid=$newPid port=$port http=$httpCode"
    $code = 1
}

if (-not $NoPause) { Read-Host '按回车关闭窗口' | Out-Null }
exit $code
