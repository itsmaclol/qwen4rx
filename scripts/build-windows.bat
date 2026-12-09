@echo off
rem Build Strata's HIP engine for Qwen4-35B-A3B (q4_lite geometry) for the RX 9070 / 9070 XT (gfx1201) on Windows.
rem Toolchain from toolchain\ only (portable MSVC + TheRock ROCm venv); nothing installed system-wide.
rem Mirrors strata\terminal\tools\hip\build_windows.bat, minus vswhere/vcvars, vision and the split engine.
setlocal EnableDelayedExpansion
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
set "SRC=%ROOT%\strata"
set "VENV=%ROOT%\toolchain\rocm"
set "MSVC=%ROOT%\toolchain\msvc"
if not defined BUILD_DIR set "BUILD_DIR=%ROOT%\build\win-gfx1201"
if not defined ARCHS set "ARCHS=gfx1201"
set "TEMP=%ROOT%\tmp" & set "TMP=%ROOT%\tmp"

if not exist "%MSVC%\setup_x64.bat" (echo Run scripts\get-msvc first & exit /b 1)
call "%MSVC%\setup_x64.bat" || exit /b 1
for /f "delims=" %%R in ('"%VENV%\Scripts\rocm-sdk.exe" path --root') do set "ROCM=%%R"
if not exist "%ROCM%\lib\llvm\bin\clang++.exe" (echo ROCm has no compiler in "%ROCM%" & exit /b 1)
set "ROCM_F=%ROCM:\=/%"
set "BITCODE=%ROCM_F%/lib/llvm/amdgcn/bitcode"
set "HIP_PLATFORM=amd" & set "HIP_PATH=%ROCM%" & set "ROCM_PATH=%ROCM%"
set "PATH=%VENV%\Scripts;%ROCM%\bin;%ROCM%\lib\llvm\bin;%PATH%"

if not exist "%BUILD_DIR%\build.ninja" (
  cmake -G Ninja -S "%SRC%\engine" -B "%BUILD_DIR%" -DCMAKE_BUILD_TYPE=Release ^
    -DSTRATA_ENABLE_HIP=ON -DSTRATA_ENABLE_CUDA=OFF -DSTRATA_BUILD_TESTS=OFF -DSTRATA_BUILD_SPLIT=OFF ^
    -DSTRATA_NATIVE_EXPERTS=ON -DSTRATA_GEOMETRY=q4_lite "-DCMAKE_HIP_ARCHITECTURES=%ARCHS%" ^
    "-DCMAKE_C_COMPILER=%ROCM_F%/lib/llvm/bin/clang.exe" "-DCMAKE_CXX_COMPILER=%ROCM_F%/lib/llvm/bin/clang++.exe" ^
    "-DCMAKE_HIP_COMPILER=%ROCM_F%/lib/llvm/bin/clang++.exe" "-DCMAKE_HIP_COMPILER_ROCM_ROOT=%ROCM_F%" ^
    "-DCMAKE_PREFIX_PATH=%ROCM_F%" "-DCMAKE_HIP_FLAGS=--rocm-path=%ROCM_F% --rocm-device-lib-path=%BITCODE%" ^
    %QRX_CMAKE_EXTRA% || exit /b 1
)
cmake --build "%BUILD_DIR%" --target strata strata-device || exit /b 1
echo BUILD-OK %BUILD_DIR%
endlocal
