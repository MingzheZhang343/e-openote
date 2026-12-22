$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$TargetBat = Join-Path $RepoRoot "Start e-openote.bat"
$IconPath = Join-Path $RepoRoot "assets\e-openote.ico"
$ShortcutPath = Join-Path $RepoRoot "e-openote.lnk"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = $TargetBat
$Shortcut.WorkingDirectory = $RepoRoot
$Shortcut.IconLocation = "$IconPath,0"
$Shortcut.WindowStyle = 7
$Shortcut.Description = "Launch e-openote Local Chemistry ELN"
$Shortcut.Save()

Write-Output "Created shortcut: $ShortcutPath"
Write-Output "TargetPath: $($Shortcut.TargetPath)"
Write-Output "IconLocation: $($Shortcut.IconLocation)"
