#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR args, int show) {
    wchar_t root[32768], exe[32768];
    DWORD len = GetModuleFileNameW(NULL, root, ARRAYSIZE(root));
    if (!len || len >= ARRAYSIZE(root) || !wcsrchr(root, L'\\')) return 1;
    *wcsrchr(root, L'\\') = 0;
    if (swprintf(exe, ARRAYSIZE(exe), L"%ls\\runtime\\python.exe", root) < 0) return 1;
    wchar_t cmd[] = L"python.exe -B qt\\app.py --self-test";
    if (wcscmp(args, L"--self-test")) *wcsstr(cmd, L" --self-test") = 0;
    STARTUPINFOW si = { .cb = sizeof(si) };
    PROCESS_INFORMATION pi = {0};
    DWORD result = 1;
    if (CreateProcessW(exe, cmd, NULL, NULL, FALSE, CREATE_NO_WINDOW,
                       NULL, root, &si, &pi)) {
        CloseHandle(pi.hThread);
        WaitForSingleObject(pi.hProcess, INFINITE);
        GetExitCodeProcess(pi.hProcess, &result);
        CloseHandle(pi.hProcess);
    }
    if (result && wcscmp(args, L"--self-test"))
        MessageBoxW(NULL, L"Vader5 Control failed to start or closed unexpectedly. Extract the entire ZIP and run runtime\\python.exe qt\\app.py in a terminal to see details.", L"Vader5 Control", MB_ICONERROR);
    return result;
}
