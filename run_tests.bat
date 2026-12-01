@echo off
rem @file run_tests.bat
rem @brief Ensure the test runner is built, then execute the core regression suite.
rem Usage: run run_tests.bat from the repository root after installing the compiler.
rem Execution guide: see EXECUTION_GUIDE.md, "Run the regression tests".
rem Responsibility: Basmala Darwish (692400400) - Test Harness & Workloads.
echo ====================================================================
echo  RUNNING COMMAND RESOURCE REPORTER TEST SUITE
echo ====================================================================

if not exist bin\test_runner.exe (
    echo Building project before running tests...
    call build.bat
    if %ERRORLEVEL% NEQ 0 exit /b 1
)

bin\test_runner.exe
