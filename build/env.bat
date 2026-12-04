@echo off
rem Toolchain environment for the wine build. Everything runs inside the
rem container, so "Z:\work" is the host directory bind-mounted at /work.
rem Paths marked <...> must match your own toolchain layout.

call C:\x64_Windows11MSVC14.36.32532.bat >nul
set CLANG_DIR=Z:\work\toolchain\clang19
set PYDIR=Z:\work\toolchain\python\python-3.12.16-win64
rem NASM is only needed without --openssl-no-asm
set NASM_DIR=Z:\work\toolchain\nasm\nasm-2.16.03
set PATH=%CLANG_DIR%\bin;%NASM_DIR%;Z:\work\toolchain\ninja;C:\Tools\SDK\10\bin\10.0.22000.0\x64;%PYDIR%\bin;%PATH%

rem Keep the build log readable: VSLANG forces English tool output, the UTF-8
rem settings keep gyp-win-tool from raising on non-ASCII bytes.
set VSLANG=1033
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

set CC=%CLANG_DIR%\bin\clang-cl.exe
set CXX=%CLANG_DIR%\bin\clang-cl.exe
set LD=link.exe
set AR=lib.exe
set GYP_MSVS_VERSION=2022
set GYP_MSVS_OVERRIDE_PATH=C:\Tools\VS2022
set PYTHON=%PYDIR%\bin\python.exe
set NINJA=Z:\work\toolchain\ninja\ninja.exe
