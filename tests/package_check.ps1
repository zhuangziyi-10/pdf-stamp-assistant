param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference = "Stop"
$Dir = (Resolve-Path -LiteralPath $Root).Path
$Bundle = Join-Path $Dir '全能办公助手V2.0'
$Exe = Join-Path $Bundle '全能办公助手 V2.0.exe'
$RunDir = Join-Path $Dir ('validation-' + [Guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $RunDir | Out-Null
function Invoke-SealDeskValidation([string[]]$Flags) {
    $p = Start-Process -FilePath $Exe -WorkingDirectory $RunDir -ArgumentList $Flags -WindowStyle Hidden -PassThru
    if (!$p.WaitForExit(60000)) { throw "测试超时 $Flags" }
    if ($p.ExitCode -ne 0) { throw "程序异常退出 $($p.ExitCode)" }
}
$Orig = $env:LOCALAPPDATA
try {
    $env:LOCALAPPDATA = $RunDir
    Invoke-SealDeskValidation -Flags @('--self-test')
    $log = Get-Content -LiteralPath (Join-Path $RunDir 'self-test.txt') -Raw -Encoding utf8
    if (!$log.Contains('SEAM AND CHANGE PASS')) { throw $log }
    Write-Output 'EXE self-test PASS'
    foreach ($mode in @('default','native')) {
        $flags = @('--smoke','--fixtures')
        if ($mode -eq 'native') {
            $flags += @('--native-render','--white')
        }
        $smoke = Join-Path $RunDir 'smoke.json'
        Invoke-SealDeskValidation -Flags $flags
        $values = Get-Content -LiteralPath $smoke -Raw -Encoding utf8 | ConvertFrom-Json | ConvertFrom-Json
        Write-Output "$mode $($values[1]) $($values[2])"
        if (!$values[1] -or !$values[0].Contains('V2.0') -or !(Test-Path -LiteralPath $values[2] -PathType Leaf)) { throw "导出异常 $values" }
        Move-Item -LiteralPath $smoke -Destination (Join-Path $RunDir "$mode.json")
        Move-Item -LiteralPath (Join-Path $RunDir 'app-preview.png') -Destination (Join-Path $RunDir "$mode.png")
    }
    Write-Output $RunDir
} finally {
    $env:LOCALAPPDATA = $Orig
}
