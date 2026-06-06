@echo off
echo Installing dependencies...
pip install -r requirements.txt

echo.
echo Building CursorHider.exe...
pyinstaller ^
  --onefile ^
  --windowed ^
  --name "CursorHider" ^
  --hidden-import "pynput.keyboard._win32" ^
  --hidden-import "pynput.mouse._win32" ^
  cursor_hider.py

echo.
if exist "dist\CursorHider.exe" (
    echo Build successful! Find CursorHider.exe in the dist\ folder.
) else (
    echo Build failed — check the output above.
)
pause
