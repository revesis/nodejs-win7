@echo off
rem Self-check for the prebuilt package: prints versions, then runs the smoke
rem suite. Expect "SUMMARY ok=25 fail=0".
setlocal
cd /d "%~dp0.."
echo === node ===
node.exe -v
echo === npm ===
node.exe "node_modules\npm\bin\npm-cli.js" -v
echo === smoke suite ===
node.exe "test\smoke.js"
endlocal
