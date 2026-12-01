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
    [DllImport("user32.dll", CharSet = CharSet.Ansi)]
    public static extern IntPtr FindWindowEx(IntPtr parent, IntPtr after, string c, string n);
    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr h, out uint processId);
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
    public static extern bool IsWindow(IntPtr h);
    [DllImport("user32.dll")]
    public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll", EntryPoint = "GetWindowTextW", CharSet = CharSet.Unicode)]
    public static extern int GetWindowText(IntPtr h, StringBuilder text, int maxCount);
    [DllImport("user32.dll")]
    public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")]
    public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, UIntPtr extraInfo);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool OpenClipboard(IntPtr owner);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool CloseClipboard();
    [DllImport("user32.dll", SetLastError = true)]
    public static extern IntPtr GetClipboardData(uint format);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern IntPtr SetClipboardData(uint format, IntPtr data);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool EmptyClipboard();
    [DllImport("user32.dll", SetLastError = true)]
    public static extern uint EnumClipboardFormats(uint format);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool IsClipboardFormatAvailable(uint format);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern IntPtr GlobalAlloc(uint flags, UIntPtr bytes);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern IntPtr GlobalLock(IntPtr memory);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern UIntPtr GlobalSize(IntPtr memory);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool GlobalUnlock(IntPtr memory);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern IntPtr GlobalFree(IntPtr memory);

    public static bool TrySnapshotClipboard(out uint[] formats, out byte[][] blocks) {
        formats = new uint[0];
        blocks = new byte[0][];
        if (!OpenClipboard(IntPtr.Zero)) return false;
        try {
            System.Collections.Generic.List<uint> ids = new System.Collections.Generic.List<uint>();
            uint previous = 0;
            uint current;
            while ((current = EnumClipboardFormats(previous)) != 0) {
                if (current != 1 && current != 7 && current != 13 && current != 16 &&
                    current < 0xC000) return false;
                ids.Add(current);
                previous = current;
            }

            byte[][] copies = new byte[ids.Count][];
            for (int i = 0; i < ids.Count; i++) {
                IntPtr handle = GetClipboardData(ids[i]);
                if (handle == IntPtr.Zero) return false;
                ulong size = GlobalSize(handle).ToUInt64();
                if (size == 0 || size > 8 * 1024 * 1024) return false;
                IntPtr source = GlobalLock(handle);
                if (source == IntPtr.Zero) return false;
                copies[i] = new byte[(int)size];
                Marshal.Copy(source, copies[i], 0, copies[i].Length);
                GlobalUnlock(handle);
            }
            formats = ids.ToArray();
            blocks = copies;
            return true;
        } finally {
            CloseClipboard();
        }
    }

    public static string ReadClipboardText() {
        if (!OpenClipboard(IntPtr.Zero)) return null;
        try {
            uint format = IsClipboardFormatAvailable(13) ? 13u : 1u;
            if (!IsClipboardFormatAvailable(format)) return null;
            IntPtr handle = GetClipboardData(format);
            if (handle == IntPtr.Zero) return null;
            IntPtr source = GlobalLock(handle);
            if (source == IntPtr.Zero) return null;
            string value = format == 13 ? Marshal.PtrToStringUni(source) : Marshal.PtrToStringAnsi(source);
            GlobalUnlock(handle);
            return value;
        } finally {
            CloseClipboard();
        }
    }

    public static bool RestoreClipboard(uint[] formats, byte[][] blocks) {
        if (formats == null || blocks == null || formats.Length != blocks.Length ||
            !OpenClipboard(IntPtr.Zero)) return false;
        try {
            if (!EmptyClipboard()) return false;
            for (int i = 0; i < formats.Length; i++) {
                if (blocks[i] == null || blocks[i].Length == 0) return false;
                IntPtr handle = GlobalAlloc(2, new UIntPtr((uint)blocks[i].Length));
                if (handle == IntPtr.Zero) return false;
                IntPtr target = GlobalLock(handle);
                if (target == IntPtr.Zero) {
                    GlobalFree(handle);
                    return false;
                }
                Marshal.Copy(blocks[i], 0, target, blocks[i].Length);
                GlobalUnlock(handle);
                if (SetClipboardData(formats[i], handle) == IntPtr.Zero) {
                    GlobalFree(handle);
                    return false;
                }
            }
            return true;
        } finally {
            CloseClipboard();
        }
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int Left, Top, Right, Bottom; }
}
"@
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$WM_SETTEXT = 0x000C; $WM_GETTEXT = 0x000D; $WM_GETTEXTLENGTH = 0x000E
$WM_CHAR = 0x0102; $WM_CLOSE = 0x0010; $BM_CLICK = 0x00F5
$MOUSEEVENTF_LEFTDOWN = 0x0002; $MOUSEEVENTF_LEFTUP = 0x0004
$SWP_NOMOVE = 0x0002; $SWP_NOZORDER = 0x0004
$CMD = 1001; $TIMEOUT = 1004; $REPEAT = 1005; $BTN_RUN = 1008
$BTN_CANCEL = 1009; $BTN_CLEAR = 1010; $STATUS = 1012
$EXPORT_JSON = 1017; $EXPORT_CSV = 1018; $BTN_COPY = 1019; $LOG = 1021
$BTN_CHART = 1022; $SELF_STATUS = 1023; $CHART = 1024
$BTN_ANALYSIS = 1025
$SETTING_WALL_TIME = 2001; $SETTING_TARGET_CPU = 2002; $SETTING_TARGET_RSS = 2003
$SETTING_SELF_CPU = 2004; $SETTING_SELF_RSS = 2005
$SETTING_APPLY = 2006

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

function Wait-Dialog([string]$title, [int]$seconds, [int]$processId) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        $after = [IntPtr]::Zero
        while ($true) {
            $dialog = [W32i]::FindWindowEx([IntPtr]::Zero, $after, '#32770', $title)
            if ($dialog -eq [IntPtr]::Zero) { break }
            [uint32]$dialogProcessId = 0
            [void][W32i]::GetWindowThreadProcessId($dialog, [ref]$dialogProcessId)
            if ($dialogProcessId -eq $processId) { return $dialog }
            $after = $dialog
        }
        Start-Sleep -Milliseconds 100
    }
    return [IntPtr]::Zero
}

function Wait-ProcessWindow([string]$className, [int]$seconds, [int]$processId) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        $after = [IntPtr]::Zero
        while ($true) {
            $window = [W32i]::FindWindowEx([IntPtr]::Zero, $after, $className, [NullString]::Value)
            if ($window -eq [IntPtr]::Zero) { break }
            [uint32]$windowProcessId = 0
            [void][W32i]::GetWindowThreadProcessId($window, [ref]$windowProcessId)
            if ($windowProcessId -eq $processId) { return $window }
            $after = $window
        }
        Start-Sleep -Milliseconds 100
    }
    return [IntPtr]::Zero
}

function Wait-WindowClosed([IntPtr]$window, [int]$seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline -and [W32i]::IsWindow($window)) {
        Start-Sleep -Milliseconds 50
    }
    return (-not [W32i]::IsWindow($window))
}

function Set-SaveDialogPath([IntPtr]$dialog, [string]$path) {
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($dialog)
    $deadline = (Get-Date).AddSeconds(5)
    $fileNameField = $null
    while ((Get-Date) -lt $deadline -and $null -eq $fileNameField) {
        $elements = $root.FindAll(
            [System.Windows.Automation.TreeScope]::Descendants,
            [System.Windows.Automation.Condition]::TrueCondition)
        foreach ($element in $elements) {
            $current = $element.Current
            if (($current.ClassName -eq 'Edit') -and ($current.AutomationId -eq '1001')) {
                $fileNameField = $element
                break
            }
        }
        if ($null -eq $fileNameField) { Start-Sleep -Milliseconds 100 }
    }
    if ($null -eq $fileNameField) {
        throw 'The Save As dialog filename field was not available through UI Automation.'
    }

    $fieldHandle = [IntPtr]$fileNameField.Current.NativeWindowHandle
    if ($fieldHandle -eq [IntPtr]::Zero) {
        throw 'The Save As dialog filename field has no native window handle.'
    }
    [void][W32i]::SendMessageStr($fieldHandle, $WM_SETTEXT, [IntPtr]::Zero, $path)
}

$binDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'bin'
$exe = Join-Path $binDir 'crr_gui.exe'
$workload = '"' + (Join-Path $binDir 'sleep_delay.exe') + '"'
$cpuWorkload = '"' + (Join-Path $binDir 'cpu_burn.exe') + '"'
$exportTestDir = Join-Path $env:TEMP ('crr-gui-export-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $exportTestDir | Out-Null

$proc = Start-Process -FilePath $exe -WorkingDirectory $binDir -PassThru
try {
    $h = Wait-ProcessWindow 'CRR_MainWindowClass' 15 $proc.Id
    Assert ($h -ne [IntPtr]::Zero) 'Main window created'

    $cmd = [W32i]::GetDlgItem($h, $CMD)
    $status = [W32i]::GetDlgItem($h, $STATUS)
    $cancel = [W32i]::GetDlgItem($h, $BTN_CANCEL)
    $log = [W32i]::GetDlgItem($h, $LOG)
    $chartButton = [W32i]::GetDlgItem($h, $BTN_CHART)
    $chart = [W32i]::GetDlgItem($h, $CHART)
    $selfStatus = [W32i]::GetDlgItem($h, $SELF_STATUS)
    Assert (-not [W32i]::IsWindowVisible($chart)) 'Empty chart stays hidden before the first sample'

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
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($cpuWorkload + ' 3500'))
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

    # A very short command may contribute only the final sample; the chart
    # should draw it without requiring a second point.
    $clear = [W32i]::GetDlgItem($h, $BTN_CLEAR)
    [void][W32i]::SendMessage($clear, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($workload + ' 1'))
    [void][W32i]::SendMessage([W32i]::GetDlgItem($h, $BTN_RUN), $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    $s = Wait-Status $status 'Completed successfully' 5
    Assert (($s -match 'Completed successfully') -and [W32i]::IsWindowVisible($chart)) 'Single-sample chart is displayed after a short run'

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
    $settingsButton = [W32i]::GetDlgItem($h, $BTN_ANALYSIS)
    [void][W32i]::PostMessage($settingsButton, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    $settingsWindow = [IntPtr]::Zero
    $deadline = (Get-Date).AddSeconds(3)
    while ((Get-Date) -lt $deadline -and $settingsWindow -eq [IntPtr]::Zero) {
        $settingsWindow = [W32i]::FindWindow('CRR_AnalysisSettingsClass', [NullString]::Value)
        Start-Sleep -Milliseconds 100
    }
    Assert ($settingsWindow -ne [IntPtr]::Zero) 'Analysis settings window opens'
    if ($settingsWindow -ne [IntPtr]::Zero) {
        [void][W32i]::SendMessageStr([W32i]::GetDlgItem($settingsWindow, $SETTING_WALL_TIME),
                                     $WM_SETTEXT, [IntPtr]::Zero, '-1')
        [void][W32i]::PostMessage([W32i]::GetDlgItem($settingsWindow, $SETTING_APPLY),
                                  $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
        $box = Wait-Dialog 'Invalid Analysis Setting' 3 $proc.Id
        Assert ($box -ne [IntPtr]::Zero) 'Negative wall-time threshold is rejected'
        if ($box -ne [IntPtr]::Zero) {
            [void][W32i]::PostMessage($box, $WM_CLOSE, [IntPtr]::Zero, [IntPtr]::Zero)
            Start-Sleep -Milliseconds 200
        }

        [void][W32i]::SendMessageStr([W32i]::GetDlgItem($settingsWindow, $SETTING_WALL_TIME),
                                     $WM_SETTEXT, [IntPtr]::Zero, '0.1')
        [void][W32i]::SendMessageStr([W32i]::GetDlgItem($settingsWindow, $SETTING_TARGET_CPU),
                                     $WM_SETTEXT, [IntPtr]::Zero, '123')
        [void][W32i]::SendMessageStr([W32i]::GetDlgItem($settingsWindow, $SETTING_TARGET_RSS),
                                     $WM_SETTEXT, [IntPtr]::Zero, '2345')
        [void][W32i]::SendMessageStr([W32i]::GetDlgItem($settingsWindow, $SETTING_SELF_CPU),
                                     $WM_SETTEXT, [IntPtr]::Zero, '6.5')
        [void][W32i]::SendMessageStr([W32i]::GetDlgItem($settingsWindow, $SETTING_SELF_RSS),
                                     $WM_SETTEXT, [IntPtr]::Zero, '789.5')
        [void][W32i]::PostMessage([W32i]::GetDlgItem($settingsWindow, $SETTING_APPLY),
                                  $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
        $deadline = (Get-Date).AddSeconds(3)
        do {
            Start-Sleep -Milliseconds 100
            $settingsWindow = [W32i]::FindWindow('CRR_AnalysisSettingsClass', [NullString]::Value)
        } while ((Get-Date) -lt $deadline -and $settingsWindow -ne [IntPtr]::Zero)
        Assert ($settingsWindow -eq [IntPtr]::Zero) 'All five analysis and warning limits apply'
    }

    [void][W32i]::SendMessageStr($timeout, $WM_SETTEXT, [IntPtr]::Zero, '0')
    [void][W32i]::SendMessageStr($repeat, $WM_SETTEXT, [IntPtr]::Zero, '2')
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($workload + ' 400'))
    Reset-Status
    [void][W32i]::PostMessage($run, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    $s = Wait-Status $status 'Benchmark complete' 10
    Assert ($s -match 'Benchmark complete \(2 runs\)') ("Custom analysis limits are used on the next benchmark: " + $s)

    # 3c. Exercise both native Save As dialogs and validate the exported files.
    $exportJson = [W32i]::GetDlgItem($h, $EXPORT_JSON)
    $exportCsv = [W32i]::GetDlgItem($h, $EXPORT_CSV)
    $copy = [W32i]::GetDlgItem($h, $BTN_COPY)

    $cancelledExportPath = Join-Path $exportTestDir 'cancelled.json'
    [void][W32i]::PostMessage($exportJson, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    $saveDialog = Wait-Dialog 'Save As' 5 $proc.Id
    Assert ($saveDialog -ne [IntPtr]::Zero) 'Save As opens for cancellation test'
    $cancelledDialogClosed = $false
    if ($saveDialog -ne [IntPtr]::Zero) {
        $cancelButton = [W32i]::GetDlgItem($saveDialog, 2)
        Assert ($cancelButton -ne [IntPtr]::Zero) 'Save As dialog exposes its Cancel button'
        if ($cancelButton -ne [IntPtr]::Zero) {
            [void][W32i]::PostMessage($cancelButton, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
            $cancelledDialogClosed = Wait-WindowClosed $saveDialog 3
        }
    }
    Assert $cancelledDialogClosed 'Cancelling Save As closes the dialog without saving'
    Assert (-not (Test-Path -LiteralPath $cancelledExportPath)) 'Cancelled export creates no file'

    $jsonPath = Join-Path $exportTestDir 'benchmark.json'
    [System.IO.File]::WriteAllText($jsonPath, 'existing file must be replaced')
    [void][W32i]::PostMessage($exportJson, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    $saveDialog = Wait-Dialog 'Save As' 5 $proc.Id
    Assert ($saveDialog -ne [IntPtr]::Zero) 'JSON export opens the native Save As dialog for an existing file'
    $overwritePrompt = [IntPtr]::Zero
    if ($saveDialog -ne [IntPtr]::Zero) {
        Set-SaveDialogPath $saveDialog $jsonPath
        [void][W32i]::PostMessage([W32i]::GetDlgItem($saveDialog, 1), $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
        $overwritePrompt = Wait-Dialog 'Confirm Save As' 5 $proc.Id
        Assert ($overwritePrompt -ne [IntPtr]::Zero) 'Existing export file triggers overwrite confirmation'
        if ($overwritePrompt -ne [IntPtr]::Zero) {
            $promptRoot = [System.Windows.Automation.AutomationElement]::FromHandle($overwritePrompt)
            $promptElements = $promptRoot.FindAll(
                [System.Windows.Automation.TreeScope]::Descendants,
                [System.Windows.Automation.Condition]::TrueCondition)
            $promptNames = @()
            $yesElement = $null
            foreach ($element in $promptElements) {
                $current = $element.Current
                if (-not [string]::IsNullOrWhiteSpace($current.Name)) {
                    $promptNames += $current.Name
                }
                if ($current.Name -eq 'Yes') {
                    $yesElement = $element
                }
            }
            $promptText = $promptNames -join ' '
            Assert ($promptText -match '(?i)already exists|replace') ("Overwrite prompt explains replacement: " + $promptText)
            $yesInvoked = $false
            if ($null -ne $yesElement) {
                $invokePattern = $null
                if ($yesElement.TryGetCurrentPattern(
                        [System.Windows.Automation.InvokePattern]::Pattern,
                        [ref]$invokePattern)) {
                    $invokePattern.Invoke()
                    $yesInvoked = $true
                }
                if (-not $yesInvoked) {
                    $clickPoint = New-Object System.Windows.Point
                    if ($yesElement.TryGetClickablePoint([ref]$clickPoint)) {
                        $cursorMoved = [W32i]::SetCursorPos(
                            [int][math]::Round($clickPoint.X),
                            [int][math]::Round($clickPoint.Y))
                        if ($cursorMoved) {
                            [W32i]::mouse_event($MOUSEEVENTF_LEFTDOWN, 0, 0, 0, [UIntPtr]::Zero)
                            [W32i]::mouse_event($MOUSEEVENTF_LEFTUP, 0, 0, 0, [UIntPtr]::Zero)
                            $yesInvoked = $true
                        }
                    }
                }
            }
            Assert $yesInvoked 'Overwrite confirmation can be activated through UI Automation'
            if (-not $yesInvoked) {
                [void][W32i]::PostMessage($overwritePrompt, $WM_CLOSE, [IntPtr]::Zero, [IntPtr]::Zero)
            }
        }
    }
    $successDialog = Wait-Dialog 'Success' 5 $proc.Id
    Assert ($successDialog -ne [IntPtr]::Zero) 'Confirming overwrite completes the JSON export'
    if ($successDialog -ne [IntPtr]::Zero) {
        [void][W32i]::PostMessage([W32i]::GetDlgItem($successDialog, 1),
                                  $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
        [void](Wait-WindowClosed $successDialog 3)
    }
    $jsonExportValid = $false
    if (Test-Path -LiteralPath $jsonPath) {
        try {
            $exportedJson = Get-Content -Raw -LiteralPath $jsonPath | ConvertFrom-Json
            $jsonExportValid = ([int]$exportedJson.runs_count -eq 2) -and (@($exportedJson.runs).Count -eq 2)
        } catch {
            $jsonExportValid = $false
        }
    }
    Assert $jsonExportValid 'Exported JSON contains the completed benchmark runs'
    $jsonAnalysisValid = $false
    if ($jsonExportValid -and $exportedJson.analysis) {
        $jsonAnalysisValid =
            (@($exportedJson.analysis.ema.values).Count -eq 2) -and
            (@($exportedJson.analysis.z_score.scores).Count -eq 2) -and
            (@($exportedJson.analysis.z_score.outliers).Count -eq 2) -and
            (@($exportedJson.analysis.threshold.hits | Where-Object { $_ }).Count -eq 2) -and
            ($exportedJson.analysis.threshold.source -eq 'custom') -and
            ([math]::Abs([double]$exportedJson.analysis.threshold.limit_sec - 0.1) -lt 0.000001) -and
            ([double]$exportedJson.resource_warning_limits.target_cpu_pct -eq 123) -and
            ([double]$exportedJson.resource_warning_limits.target_rss_mib -eq 2345) -and
            ([double]$exportedJson.resource_warning_limits.crr_self_cpu_pct -eq 6.5) -and
            ([double]$exportedJson.resource_warning_limits.crr_self_rss_mib -eq 789.5)
    }
    Assert $jsonAnalysisValid 'JSON preserves benchmark algorithms, threshold results, and warning limits'

    $csvPath = Join-Path $exportTestDir 'benchmark.csv'
    [void][W32i]::PostMessage($exportCsv, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
    $saveDialog = Wait-Dialog 'Save As' 5 $proc.Id
    Assert ($saveDialog -ne [IntPtr]::Zero) 'CSV export opens the native Save As dialog'
    if ($saveDialog -ne [IntPtr]::Zero) {
        Set-SaveDialogPath $saveDialog $csvPath
        [void][W32i]::PostMessage([W32i]::GetDlgItem($saveDialog, 1), $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
        $successDialog = Wait-Dialog 'Success' 5 $proc.Id
        Assert ($successDialog -ne [IntPtr]::Zero) 'CSV export reports a successful save'
        if ($successDialog -ne [IntPtr]::Zero) {
            [void][W32i]::PostMessage([W32i]::GetDlgItem($successDialog, 1), $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
            $deadline = (Get-Date).AddSeconds(3)
            while ((Get-Date) -lt $deadline -and [W32i]::IsWindow($successDialog)) {
                Start-Sleep -Milliseconds 50
            }
        }
    }
    $csvExportValid = $false
    if (Test-Path -LiteralPath $csvPath) {
        try {
            $exportedCsv = @(Import-Csv -LiteralPath $csvPath)
            $csvExportValid = ($exportedCsv.Count -ge 2) -and
                ($exportedCsv[0].run -eq '1') -and ($exportedCsv[1].run -eq '2')
        } catch {
            $csvExportValid = $false
        }
    }
    Assert $csvExportValid 'Exported CSV contains the completed benchmark runs'
    $csvAnalysisValid = $false
    if ($csvExportValid) {
        $csvAnalysisValid =
            ($exportedCsv[0].wall_time_ema_sec -ne '') -and
            ($exportedCsv[0].wall_time_z_score -ne '') -and
            ($exportedCsv[0].wall_time_outlier -in @('true', 'false')) -and
            ([math]::Abs([double]$exportedCsv[0].wall_time_threshold_sec - 0.1) -lt 0.000001) -and
            ($exportedCsv[0].wall_time_threshold_hit -eq 'true') -and
            ([double]$exportedCsv[0].target_cpu_warning_limit_pct -eq 123) -and
            ([double]$exportedCsv[0].target_rss_warning_limit_mib -eq 2345) -and
            ([double]$exportedCsv[0].crr_self_cpu_warning_limit_pct -eq 6.5) -and
            ([double]$exportedCsv[0].crr_self_rss_warning_limit_mib -eq 789.5)
    }
    Assert $csvAnalysisValid 'CSV retains existing fields and appends analysis and warning-limit columns'

    [uint32[]]$clipboardFormats = $null
    [byte[][]]$clipboardBlocks = $null
    $clipboardRestorable = [W32i]::TrySnapshotClipboard(
        [ref]$clipboardFormats, [ref]$clipboardBlocks)
    if ($clipboardRestorable) {
        $expectedClipboardText = Get-Text $log
        try {
            [void][W32i]::PostMessage($copy, $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
            $copiedDialog = Wait-Dialog 'Copied' 3 $proc.Id
            Assert ($copiedDialog -ne [IntPtr]::Zero) 'Copy Report confirms successful clipboard copy'
            if ($copiedDialog -ne [IntPtr]::Zero) {
                [void][W32i]::PostMessage([W32i]::GetDlgItem($copiedDialog, 1),
                                          $BM_CLICK, [IntPtr]::Zero, [IntPtr]::Zero)
                [void](Wait-WindowClosed $copiedDialog 3)
            }
            $clipboardText = [W32i]::ReadClipboardText()
            Assert ($clipboardText -ceq $expectedClipboardText) 'Clipboard text matches the displayed report'
        } finally {
            $clipboardRestored = [W32i]::RestoreClipboard(
                $clipboardFormats, $clipboardBlocks)
            Assert $clipboardRestored 'Pre-test clipboard contents are restored'
        }
    } else {
        Write-Host 'SKIP  Clipboard copy test: original clipboard content could not be preserved'
    }

    # 4. Export actions must be unavailable mid-run, and cancelling a benchmark
    #    must not count the run that was interrupted.
    [void][W32i]::SendMessageStr($repeat, $WM_SETTEXT, [IntPtr]::Zero, '3')
    [void][W32i]::SendMessageStr($cmd, $WM_SETTEXT, [IntPtr]::Zero, ($workload + ' 6000'))
    Reset-Status
    [void][W32i]::PostMessage($cmd, $WM_CHAR, [IntPtr]13, [IntPtr]1)
    $s = Wait-Status $status 'Live target.*CPU .*RSS' 5
    Assert ($s -match 'Live target') 'Long benchmark reaches live monitoring state'
    $responsive = [W32i]::SetWindowPos($h, [IntPtr]::Zero, 0, 0, ($origW + 80), ($origH + 40), ($SWP_NOMOVE -bor $SWP_NOZORDER))
    $liveAfterResize = Wait-Status $status 'Live target.*CPU .*RSS' 3
    [void][W32i]::SetWindowPos($h, [IntPtr]::Zero, 0, 0, $origW, $origH, ($SWP_NOMOVE -bor $SWP_NOZORDER))
    Assert ($responsive -and ($liveAfterResize -match 'Live target')) 'GUI remains responsive while live chart samples update'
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
    if (Test-Path -LiteralPath $exportTestDir) {
        Remove-Item -LiteralPath $exportTestDir -Recurse -Force
    }
}

Write-Host ("GUI interaction failures: " + $script:failures)
exit $(if ($script:failures -eq 0) { 0 } else { 1 })
