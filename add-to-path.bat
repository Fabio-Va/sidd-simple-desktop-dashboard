@echo off
rem Aggiunge la cartella di SiDD al PATH dell'utente corrente (nessun permesso admin).
set "D=%~dp0"
set "D=%D:~0,-1%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=$env:D; $p=[Environment]::GetEnvironmentVariable('Path','User'); $parts=@(); if($p){$parts=@($p -split ';' | Where-Object {$_})}; if($parts -contains $d){'Gia presente nel PATH: '+$d}else{[Environment]::SetEnvironmentVariable('Path',(($parts+$d) -join ';'),'User'); 'Aggiunto al PATH utente: '+$d}"
echo.
echo Apri un NUOVO terminale e scrivi: SiDD
pause
