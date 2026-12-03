@echo off
rem Roda o Mike. Se o programa cair por algum erro, ele reinicia sozinho em 3 segundos.
rem Para fechar de vez: aperte q na janela da camera (ou feche esta janela).
cd /d "%~dp0pc"
:de_novo
"..\.venv\Scripts\python.exe" mike.py %*
if %errorlevel%==0 goto fim
echo.
echo O Mike caiu (erro %errorlevel%). Reiniciando em 3 segundos... (feche esta janela para parar)
timeout /t 3 >nul
goto de_novo
:fim
pause
