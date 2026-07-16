@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
.venv\Scripts\python setup.py build_ext --inplace
if exist matching\_matching_engine*.pyd (
    echo BUILD_OK
) else (
    echo BUILD_FAILED
)
