@echo off
chcp 65001 >nul
echo ========================================
echo RVC Voice Conversion Tool (Official + GPU)
echo ========================================
echo.

if "%~1"=="" (
    echo Usage:
    echo   rvc_convert.bat ^<model_name^> ^<input_file^> ^[output_file^]
    echo.
    echo Examples:
    echo   rvc_convert.bat female_coco.pth test_input.wav output.wav
    echo   rvc_convert.bat male_god.pth test_input.wav
    echo.
    echo Available models:
    echo   female_coco.pth, male_god.pth, female_polaris.pth
    echo   lubenwei.pth, mambo.pth, lazy_sheep.pth
    echo   dingzhen.pth, trump.pth, female_senior.pth, male_youth.pth
    goto :eof
)

set MODEL=%~1
set INPUT=%~f2
if "%~3"=="" (
    set OUTPUT=%~dpn2_output.wav
) else (
    set OUTPUT=%~f3
)

echo Model: %MODEL%
echo Input: %INPUT%
echo Output: %OUTPUT%
echo.

cd /d d:\333\rvc_official2
d:\333\rvc_venv\Scripts\python.exe tools\infer_cli.py --model_name "%MODEL%" --input_path "%INPUT%" --opt_path "%OUTPUT%"

echo.
echo ========================================
echo Conversion completed!
echo Output file: %OUTPUT%
echo ========================================
