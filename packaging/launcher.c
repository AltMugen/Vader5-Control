#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR args, int show) {
    wchar_t root[32768], exe[32768];
    DWORD len = GetModuleFileNameW(NULL, root, ARRAYSIZE(root));
    if (!len || len >= ARRAYSIZE(root) || !wcsrchr(root, L'\\')) return 1;
    *wcsrchr(root, L'\\') = 0;
    if (swprintf(exe, ARRAYSIZE(exe), L"%ls\\runtime\\python.exe", root) < 0) return 1;
    wchar_t cmd[256] = L"python.exe -B qt\\app.py";
    BOOL self_test = !wcscmp(args, L"--self-test");
    BOOL restart = FALSE;
    if (self_test) wcscat(cmd, L" --self-test");
    else if (*args) {
        const wchar_t *prefix = L"--elevated-restart ";
        size_t n = wcslen(prefix);
        if (wcsncmp(args, prefix, n)) return 2;
        const wchar_t *p = args + n, *q = p;
        while (*q >= L'0' && *q <= L'9') q++;
        if (q == p || q-p > 10 || *p == L'0' || *q++ != L' ' || wcslen(q) != 32) return 2;
        for (const wchar_t *t=q; *t; t++) if (!((*t>=L'0'&&*t<=L'9')||(*t>=L'a'&&*t<=L'f'))) return 2;
        wcscat(cmd,L" ");wcscat(cmd,args);restart=TRUE;
    }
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
    if (result && !self_test && !restart)
        MessageBoxW(NULL, L"Vader5 Control failed to start or closed unexpectedly. Extract the entire ZIP and run runtime\\python.exe qt\\app.py in a terminal to see details.", L"Vader5 Control", MB_ICONERROR);
    return result;
}
