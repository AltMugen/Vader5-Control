#include "core/windows/SDL_windows.h"

static void Vader5_RumbleLog(const char *format, ...)
{
    WCHAR path[4096];
    const DWORD length = GetEnvironmentVariableW(L"VADER5_RUMBLE_LOG", path, SDL_arraysize(path));
    if (!length || length >= SDL_arraysize(path)) {
        return;
    }
    HANDLE file = CreateFileW(path, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE,
                              NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) {
        return;
    }
    char message[384], line[448];
    va_list args;
    va_start(args, format);
    SDL_vsnprintf(message, sizeof(message), format, args);
    va_end(args);
    SDL_snprintf(line, sizeof(line), "[pid=%lu] %s\r\n", (unsigned long)GetCurrentProcessId(), message);
    DWORD written;
    WriteFile(file, line, (DWORD)SDL_strlen(line), &written, NULL);
    CloseHandle(file);
}
