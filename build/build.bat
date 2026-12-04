@echo off
rem Incremental build driver. -j4 under wine keeps compile memory sane; the
rem link steps are serialised by build/tools/serialise-links.py.
call C:\node\env.bat
cd /d C:\node
echo NINJA_START %DATE% %TIME%
%NINJA% --version
%NINJA% -C out\Release -j 4 %*
echo NINJA_EXIT=%ERRORLEVEL%
