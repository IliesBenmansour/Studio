# Crée le seul fichier hors de ce dossier : le raccourci Studio sur le Bureau.
$root = Split-Path $PSScriptRoot -Parent
$link = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Studio.lnk'
$shell = New-Object -ComObject WScript.Shell
if (Test-Path $link) {
  $old = $shell.CreateShortcut($link)
  if ($old.Arguments -notlike "*$root\studio.pyw*") { throw "Un autre raccourci « Studio » existe déjà sur le Bureau. Renommez-le puis relancez." }
}
$s = $shell.CreateShortcut($link)
$s.TargetPath = "$root\.venv\Scripts\pythonw.exe"
$s.Arguments = "`"$root\studio.pyw`""
$s.WorkingDirectory = $root
$s.IconLocation = "$root\studio.ico"
$s.Description = 'Studio'
$s.Save()
Write-Host "Raccourci : $link"
