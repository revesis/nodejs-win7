@echo off
rem Configure the tree with gyp's ninja generator and clang-cl.
rem
rem   --openssl-no-asm  OPENSSL_cleanse lives only in openssl's no-asm source
rem                     list, so the asm path cannot link without extra work.
rem   --v8-disable-temporal-support
rem                     Temporal needs a Rust toolchain.
call C:\node\env.bat
cd /d C:\node
%PYTHON% configure.py --ninja --clang-cl=19.1.7 --dest-cpu=x64 ^
    --v8-disable-temporal-support --openssl-no-asm
echo CONFIGURE_EXIT=%ERRORLEVEL%
