# Waits until Workbench shows no "Reimport ..." dialog, then rebuilds the castle resources and verifies them.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
Add-Type @"
using System; using System.Text; using System.Runtime.InteropServices; using System.Collections.Generic;
public class Win {
  public delegate bool P(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(P p, IntPtr l);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  public static List<string> Titles(uint pid) {
    var r = new List<string>();
    EnumWindows((h, l) => { uint p; GetWindowThreadProcessId(h, out p);
      if (p == pid && IsWindowVisible(h)) { var s = new StringBuilder(256); GetWindowText(h, s, 256); r.Add(s.ToString()); } return true; }, IntPtr.Zero);
    return r;
  }
}
"@
$deadline = (Get-Date).AddMinutes(60)
while ((Get-Date) -lt $deadline) {
    $wb = Get-Process | Where-Object { $_.ProcessName -match 'ArmaReforgerWorkbench' } | Select-Object -First 1
    if ($wb -and -not ([Win]::Titles([uint32]$wb.Id) -match '^Reimport')) {
        Start-Sleep -Seconds 5
        # touching the model sources forces Workbench to really rebuild them
        Get-ChildItem ..\..\..\Prefabs\Structures\ZohakCastle_01\*.fbx | ForEach-Object { $_.LastWriteTime = Get-Date }
        python rebuild_wb.py
        Start-Sleep -Seconds 5
        python check_built.py
        exit $LASTEXITCODE
    }
    Start-Sleep -Seconds 5
}
"Dialogs still open (or Workbench closed) after 60 minutes; nothing rebuilt."
exit 1
