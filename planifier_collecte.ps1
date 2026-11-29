$ErrorActionPreference = 'Stop'
$dossier = $PSScriptRoot
$q = [char]34
$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument ('/c ' + $q + $q + $dossier + '\collecte_auto.bat' + $q + $q) -WorkingDirectory $dossier
$quand = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Thursday -At '21:00'
$reglages = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 50)
if ($env:STAGE_FINDER_ESSAI) { $action; $quand; Write-Host 'Essai : aucune tache creee'; exit }
$null = Register-ScheduledTask -TaskName 'Stage Finder - collecte' -Action $action -Trigger $quand -Settings $reglages -Force
Write-Host 'Tache creee : lundi et jeudi a 21:00'
