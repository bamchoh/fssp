# メモリの見張り番。
# 空きメモリが -MinFreeMB を切ったら、同時実行（--out logs/pf_*）の求解プロセスのうち
# いちばんメモリを使っているものを、親プロセスごと止める。元の実行（c15_*）は止めない。
# refute.py のプロセスがなくなったら終了する。記録は logs/watchdog.log。
param(
    [int]$MinFreeMB = 1500,
    [int]$IntervalSec = 60,
    [switch]$DryRun
)
$log = 'D:\dev\new-fssp\search\logs\watchdog.log'
function Write-Log($msg) {
    $line = '{0}  {1}' -f (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'), $msg
    Add-Content -Path $log -Value $line -Encoding UTF8
    if ($DryRun) { Write-Output $line }
}
Write-Log "開始: 空き $MinFreeMB MB 未満で pf_* の最大プロセスを停止"
while ($true) {
    $procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'"
    $parents = @{}
    foreach ($p in $procs) {
        if ($p.CommandLine -match 'refute\.py') { $parents[[int]$p.ProcessId] = $p.CommandLine }
    }
    if ($parents.Count -eq 0) { Write-Log '求解プロセスがなくなったので終了'; break }
    $free = [int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024)
    if ($free -lt $MinFreeMB -or $DryRun) {
        $cands = foreach ($p in $procs) {
            $pp = [int]$p.ParentProcessId
            if ($parents.ContainsKey($pp) -and $parents[$pp] -match '--out logs/(pf_\S+)') {
                [pscustomobject]@{ Pid = [int]$p.ProcessId; Parent = $pp; MB = [int]($p.WorkingSetSize / 1MB); Run = $Matches[1] }
            }
        }
        $top = $cands | Sort-Object MB -Descending | Select-Object -First 1
        if ($null -eq $top) {
            Write-Log "空き $free MB: 止められる pf_* プロセスがない（元の実行は止めない）"
        } elseif ($DryRun) {
            Write-Log "[試行] 空き $free MB: 止める候補は $($top.Run)（$($top.MB) MB）"
            break
        } else {
            Stop-Process -Id $top.Pid -Force -ErrorAction SilentlyContinue
            Stop-Process -Id $top.Parent -Force -ErrorAction SilentlyContinue
            Write-Log "空き $free MB: $($top.Run)（$($top.MB) MB）を停止"
        }
    }
    Start-Sleep -Seconds $IntervalSec
}
