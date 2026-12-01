# Drives the real GUI through the interactions that produced past defects:
# Enter-to-run, live resource/chart dashboard, CRR self metrics, benchmark chart
# toggling, resize/reflow, invalid fields, export gating, cancellation, and close.
# Exits 0 only if every assertion passes.
# Execution guide: see EXECUTION_GUIDE.md, "Run the regression tests", for
# invocation and the interaction scenarios covered here.
$ErrorActionPreference = 'Stop'
Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;

public static class W32i {
    [DllImport("user32.dll", CharSet = CharSet.Ansi)]
    public static extern IntPtr FindWindow(string c, string n);
    [DllImport("user32.dll")]
    public static extern IntPtr GetDlgItem(IntPtr h, int id);
    [DllImport("user32.dll")]
    public static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll", EntryPoint = "SendMessageW", CharSet = CharSet.Unicode)]
    public static extern IntPtr SendMessageStr(IntPtr h, uint m, IntPtr w, string l);
    [DllImport("user32.dll", EntryPoint = "SendMessageW", CharSet = CharSet.Unicode)]
    public static extern IntPtr SendMessageGet(IntPtr h, uint m, IntPtr w, StringBuilder l);
    [DllImport("user32.dll")]
    public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll")]
    public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")]
    public static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll")]
    public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll", EntryPoint = "GetWindowTextW", CharSet = CharSet.Unicode)]
    public static extern int GetWindowText(IntPtr h, StringBuilder text, int maxCount);
    [DllImport("user32.dll")]
    public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int Left, Top, Right, Bottom; }
}
"@
$WM_SETTEXT = 0x000C; $WM_GETTEXT = 0x000D; $WM_GETTEXTLENGTH = 0x000E
$WM_CHAR = 0x0102; $WM_CLOSE = 0x0010; $BM_CLICK = 0x00F5
$SWP_NOMOVE = 0x0002; $SWP_NOZORDER = 0x0004
$CMD = 1001; $TIMEOUT = 1004; $REPEAT = 1005; $BTN_RUN = 1008
$BTN_CANCEL = 1009; $BTN_CLEAR = 1010; $STATUS = 1012
$EXPORT_JSON = 1017; $EXPORT_CSV = 1018; $BTN_COPY = 1019; $LOG = 1021
$BTN_CHART = 1022; $SELF_STATUS = 1023; $CHART = 1024

$script:failures = 0
function Assert([bool]$cond, [string]$name) {
    if ($cond) { Write-Host ("PASS  " + $name) }
    else { Write-Host ("FAIL  " + $name); $script:failures++ }
}

function Get-Text([IntPtr]$h) {
    $len = [int][W32i]::SendMessage($h, $WM_GETTEXTLENGTH, [IntPtr]::Zero, [IntPtr]::Zero)
    $sb = New-Object System.Text.StringBuilder ($len + 1)
    [void][W32i]::SendMessageGet($h, $WM_GETTEXT, [IntPtr]($len + 1), $sb)
    return $sb.ToString()
}

function Get-WindowTitle([IntPtr]$h) {
    $sb = New-Object System.Text.StringBuilder 128
    [void][W32i]::GetWindowText($h, $sb, $sb.Capacity)
    return $sb.ToString()
}

function Wait-Status([IntPtr]$h, [string]$pattern, [int]$seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        $s = Get-Text $h
        if ($s -match $pattern) { return $s }
        Start-Sleep -Milliseconds 100
    }
    return (Get-Text $h)
}

$binDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'bin'
$exe = Join-Path $binDir 'crr_gui.exe'
$workload = '"' + (Join-Path $binDir 'sleep_delay.exe') + '"'
$cpuWorkload = '"' + (Join-Path $binDir 'cpu_burn.exe') + '"'

$proc = Start-Process -FilePath $exe -WorkingDirectory $binDir -PassThru
try {
    $deadline = (Get-Date).AddSeconds(15); $h = [IntPtr]::Zero
    while ((Get-Date) -lt $deadline -and $h -eq [IntPtr]::Zero) {
        $h = [W32i]::FindWindow('CRR_MainWindowClass', [NullString]::Value); Start-Sleep -Milliseconds 150
    }
    Assert ($h -ne [IntPtr]::Zero) 'Main window created'

    $cmd = [W32i]::GetDlgItem($h, $CMD)
    $status = [W32i]::GetDlgItem($h, $STATUS)
    $cancel = [W32i]::GetDlgItem($h, $BTN_CANCEL)
    $log = [W32i]::GetDlgItem($h, $LOG)
    $chartButton = [W32i]::GetDlgItem($h, $BTN_CHART)
    $chart = [W32i]::GetDlgItem($h, $CHART)
    $selfStatus = [W32i]::GetDlgItem($h, $SELF_STATUS)

    # Window geometry, used to verify that resizing reflows the controls.
    $wr = New-Object W32i+RECT
    [void][W32i]::GetWindowRect($h, [ref]$wr)
    $origW = $wr.Right - $wr.Left; $origH = $wr.Bottom - $wr.Top
    $cr = New-Object W32i+RECT
    [void][W32i]::GetWindowRect($cmd, [ref]$cr)
    $cmdW0 = $cr.Right - $cr.Left
    [void][W32i]::GetWindowRect($log, [ref]$cr)
    $logW0 = $cr.Right - $cr.Left

    # 1. Enter in the command field runs the command (EDIT subclass -> BN_CLICKED).
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($cpuWorkload + ' 1200'))
    [void][W32i]::PostMessage($cmd, $WM_CHAR, [IntPtr]13, [IntPtr]1)
    $live = Wait-Status $status 'Live target.*CPU .*RSS' 5
    Assert (($live -match 'CPU') -and ($live -match 'RSS')) ("Live target dashboard shows CPU and RSS: " + $live)
    $live = Wait-Status $status 'CPU .* HIGH' 5
    Assert ($live -match 'CPU .* HIGH') ("High target CPU is marked HIGH: " + $live)
    $s = Wait-Status $status 'Completed successfully' 10
    Assert ($s -match 'Completed successfully') ("Enter triggers run: " + $s)
    Assert ([W32i]::IsWindowVisible($chart) -and [W32i]::IsWindowVisible($log)) 'Live chart and text report are visible together'
    Assert ((Get-WindowTitle $chartButton) -eq 'Expand Chart') 'Combined view offers an expanded chart'
    Assert ((Get-Text $selfStatus) -match 'CRR self-performance: CPU') 'GUI reports CRR self CPU and RSS'
    [void][W32i]::SendMessage($chartButton, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    Assert ([W32i]::IsWindowVisible($chart) -and (-not [W32i]::IsWindowVisible($log))) 'Expand Chart uses the full results pane'
    [void][W32i]::SendMessage($chartButton, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    Assert ([W32i]::IsWindowVisible($chart) -and [W32i]::IsWindowVisible($log)) 'Show Report restores the combined view'

    # 2. Resizing the window reflows every control proportionally.
    [void][W32i]::SetWindowPos($h, [IntPtr]::Zero, 0, 0, ($origW + 240), ($origH + 160), ($SWP_NOMOVE -bor $SWP_NOZORDER))
    Start-Sleep -Milliseconds 400
    [void][W32i]::GetWindowRect($h, [ref]$wr)
    $grownW = $wr.Right - $wr.Left
    [void][W32i]::GetWindowRect($cmd, [ref]$cr)
    $cmdW1 = $cr.Right - $cr.Left
    [void][W32i]::GetWindowRect($log, [ref]$cr)
    $logW1 = $cr.Right - $cr.Left
    Assert ($grownW -gt $origW) ("Window resizes (" + $origW + " -> " + $grownW + ")")
    Assert (($cmdW1 -gt $cmdW0) -and ($logW1 -gt $logW0)) ("Controls reflow (command " + $cmdW0 + " -> " + $cmdW1 + ", log " + $logW0 + " -> " + $logW1 + ")")
    [void][W32i]::SetWindowPos($h, [IntPtr]::Zero, 0, 0, $origW, $origH, ($SWP_NOMOVE -bor $SWP_NOZORDER))
    Start-Sleep -Milliseconds 400
    [void][W32i]::GetWindowRect($cmd, [ref]$cr)
    $cmdW2 = $cr.Right - $cr.Left
    Assert ((($cmdW2 - $cmdW0) -le 2) -and (($cmdW2 - $cmdW0) -ge -2)) ("Controls return to original layout (command " + $cmdW2 + ")")

    # 3. Non-numeric or out-of-range fields are rejected with a modal message.
    $timeout = [W32i]::GetDlgItem($h, $TIMEOUT)
    $repeat = [W32i]::GetDlgItem($h, $REPEAT)
    $run = [W32i]::GetDlgItem($h, $BTN_RUN)

    function Get-InvalidBox([string]$fieldValue, [IntPtr]$field) {
        [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($workload + ' 400'))
        [void][W32i]::SendMessageStr($field, $WM_SETTEXT, [IntPtr]::Zero, $fieldValue)
        [void][W32i]::PostMessage($run, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
        $box = [IntPtr]::Zero
        $deadline = (Get-Date).AddSeconds(3)
        while ((Get-Date) -lt $deadline -and $box -eq [IntPtr]::Zero) {
            $box = [W32i]::FindWindow('#32770', 'Invalid Input'); Start-Sleep -Milliseconds 100
        }
        return $box
    }

    $box = Get-InvalidBox 'abc' $timeout
    Assert ($box -ne [IntPtr]::Zero) "Timeout 'abc' is rejected with a message"
    if ($box -ne [IntPtr]::Zero) {
        $text = Get-Text ([W32i]::GetDlgItem($box, 0xFFFF))
        Assert ($text -match 'Timeout') ("Message names the timeout field: " + $text)
        [void][W32i]::PostMessage($box, $WM_CLOSE, [IntPtr]::Zero, [IntPtr]::Zero)
        Start-Sleep -Milliseconds 300
    }

    $box = Get-InvalidBox '-5' $timeout
    Assert ($box -ne [IntPtr]::Zero) "Timeout '-5' is rejected with a message"
    if ($box -ne [IntPtr]::Zero) {
        [void][W32i]::PostMessage($box, $WM_CLOSE, [IntPtr]::Zero, [IntPtr]::Zero)
        Start-Sleep -Milliseconds 300
    }
    [void][W32i]::SendMessageStr($timeout, $WM_SETTEXT, [IntPtr]::Zero, '0')

    $box = Get-InvalidBox 'abc' $repeat
    Assert ($box -ne [IntPtr]::Zero) "Repeat count 'abc' is rejected with a message"
    if ($box -ne [IntPtr]::Zero) {
        $text = Get-Text ([W32i]::GetDlgItem($box, 0xFFFF))
        Assert ($text -match 'Repeat') ("Message names the repeat field: " + $text)
        [void][W32i]::PostMessage($box, $WM_CLOSE, [IntPtr]::Zero, [IntPtr]::Zero)
        Start-Sleep -Milliseconds 300
    }

    $box = Get-InvalidBox '0' $repeat
    Assert ($box -ne [IntPtr]::Zero) "Repeat count '0' is rejected with a message"
    if ($box -ne [IntPtr]::Zero) {
        $text = Get-Text ([W32i]::GetDlgItem($box, 0xFFFF))
        Assert ($text -match 'Repeat') ("Message names the repeat field for 0: " + $text)
        [void][W32i]::PostMessage($box, $WM_CLOSE, [IntPtr]::Zero, [IntPtr]::Zero)
        Start-Sleep -Milliseconds 300
    }

    $clear = [W32i]::GetDlgItem($h, $BTN_CLEAR)
    function Reset-Status {
        # Clear resets the status label, so the next Wait-Status cannot match a
        # completion message left over from an earlier step.
        [void][W32i]::SendMessage($clear, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    }

    # 3b. Valid values still run: timeout 2 s, two repetitions. A benchmark
    #     status is intentionally different from the single-run message above,
    #     which proves the run really happened.
    [void][W32i]::SendMessageStr($timeout, $WM_SETTEXT, [IntPtr]::Zero, '2')
    [void][W32i]::SendMessageStr($repeat, $WM_SETTEXT, [IntPtr]::Zero, '2')
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($workload + ' 400'))
    Reset-Status
    [void][W32i]::PostMessage($cmd, $WM_CHAR, [IntPtr]13, [IntPtr]1)
    $s = Wait-Status $status 'Benchmark complete' 10
    Assert ($s -match 'Benchmark complete \(2 runs\)') ("Valid values run a 2-run benchmark: " + $s)
    Assert ([W32i]::IsWindowVisible($chart) -and [W32i]::IsWindowVisible($log)) 'Benchmark chart and text report are visible together'
    Assert ((Get-WindowTitle $chartButton) -eq 'Expand Chart') 'Benchmark chart can expand to full pane'
    [void][W32i]::SendMessageStr($timeout, $WM_SETTEXT, [IntPtr]::Zero, '0')

    # 4. Export actions must be unavailable mid-run, and cancelling a benchmark
    #    must not count the run that was interrupted.
    $exportJson = [W32i]::GetDlgItem($h, $EXPORT_JSON)
    $exportCsv = [W32i]::GetDlgItem($h, $EXPORT_CSV)
    $copy = [W32i]::GetDlgItem($h, $BTN_COPY)
    [void][W32i]::SendMessageStr($repeat, $WM_SETTEXT, [IntPtr]::Zero, '3')
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($workload + ' 6000'))
    Reset-Status
    [void][W32i]::PostMessage($cmd, $WM_CHAR, [IntPtr]13, [IntPtr]1)
    $s = Wait-Status $status 'Live target.*CPU .*RSS' 5
    Assert ($s -match 'Live target') 'Long benchmark reaches live monitoring state'
    Assert ((-not [W32i]::IsWindowEnabled($exportJson)) -and (-not [W32i]::IsWindowEnabled($exportCsv)) -and (-not [W32i]::IsWindowEnabled($copy))) 'Export actions are disabled while a run is active'
    [void][W32i]::SendMessage($cancel, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    $s = Wait-Status $status 'cancelled after 0 of 3' 6
    Assert ($s -match 'cancelled after 0 of 3') ("Cancelled benchmark counts only completed runs: " + $s)
    Assert (([W32i]::IsWindowEnabled($exportJson)) -and ([W32i]::IsWindowEnabled($exportCsv)) -and ([W32i]::IsWindowEnabled($copy))) 'Export actions return after the run finishes'

    # 5. Cancel aborts a single long run and reports cancellation.
    [void][W32i]::SendMessageStr($repeat, $WM_SETTEXT, [IntPtr]::Zero, '1')
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($workload + ' 6000'))
    Reset-Status
    [void][W32i]::PostMessage($cmd, $WM_CHAR, [IntPtr]13, [IntPtr]1)
    $s = Wait-Status $status 'Live target.*CPU .*RSS' 5
    Assert ($s -match 'Live target') 'Long run reaches live monitoring state'
    [void][W32i]::SendMessage($cancel, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    $s = Wait-Status $status 'cancelled' 6
    Assert ($s -match 'cancelled') ("Cancel reports cancellation: " + $s)

    # 6. Closing the window during a run must cancel the worker and exit quickly.
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($workload + ' 6000'))
    Reset-Status
    [void][W32i]::PostMessage($cmd, $WM_CHAR, [IntPtr]13, [IntPtr]1)
    $s = Wait-Status $status 'Live target.*CPU .*RSS' 5
    Assert ($s -match 'Live target') 'Run reaches live monitoring before close'
    $closeStart = Get-Date
    [void][W32i]::PostMessage($h, $WM_CLOSE, [IntPtr]::Zero, [IntPtr]::Zero)
    $exited = $proc.WaitForExit(10000)
    $elapsed = ((Get-Date) - $closeStart).TotalSeconds
    Assert $exited 'Window close terminates the process while a run is active'
    Assert ($elapsed -lt 6.0) ("Close-mid-run returns within 6 s (took {0:N2} s)" -f $elapsed)
    if ($exited) { Assert ($proc.ExitCode -eq 0) ("GUI exit code 0 (got " + $proc.ExitCode + ")") }
} finally {
    if (-not $proc.HasExited) { $proc.Kill() }
}

Write-Host ("GUI interaction failures: " + $script:failures)
exit $(if ($script:failures -eq 0) { 0 } else { 1 })
