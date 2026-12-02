/* Recovery for the current AirCursor workspace. Standard pipes are private to its launcher. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <tlhelp32.h>

enum { HOTKEY = 0x41D, HEARTBEAT_TIMEOUT = 4500, RETURN_TIMEOUT = 1500 };

static HANDLE parent_process(void)
{
    PROCESSENTRY32W entry = {0};
    DWORD parent = 0;
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snapshot == INVALID_HANDLE_VALUE)
        return NULL;
    entry.dwSize = sizeof(entry);
    if (Process32FirstW(snapshot, &entry)) {
        do {
            if (entry.th32ProcessID == GetCurrentProcessId()) {
                parent = entry.th32ParentProcessID;
                break;
            }
        } while (Process32NextW(snapshot, &entry));
    }
    CloseHandle(snapshot);
    if (parent) {
        FILETIME started, own_started, ignored;
        HANDLE process = OpenProcess(SYNCHRONIZE | PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, parent);
        if (process) {
            if (GetProcessTimes(process, &started, &ignored, &ignored, &ignored) &&
                GetProcessTimes(GetCurrentProcess(), &own_started, &ignored, &ignored, &ignored) &&
                CompareFileTime(&started, &own_started) <= 0)
                return process;
            CloseHandle(process);
        }
    }
    return NULL;
}

static BOOL reply(char code)
{
    DWORD written = 0;
    return WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), &code, 1, &written, NULL) && written == 1;
}

int main(void)
{
    HANDLE parent = parent_process();
    HANDLE input = GetStdHandle(STD_INPUT_HANDLE);
    ULONGLONG last, check, returning = 0;
    MSG message;
    BOOL armed = FALSE, paused = FALSE;
    DWORD available;
    if (!parent)
        return 1;
    PeekMessageW(&message, NULL, 0, 0, PM_NOREMOVE);
    if (!RegisterHotKey(NULL, HOTKEY, MOD_CONTROL | MOD_ALT | MOD_SHIFT | MOD_NOREPEAT, VK_BACK)) {
        reply('F');
        CloseHandle(parent);
        return 2;
    }
    if (!reply('R'))
        goto done;
    last = check = GetTickCount64();
    for (;;) {
        ULONGLONG now;
        DWORD result = MsgWaitForMultipleObjects(1, &parent, FALSE, 250, QS_ALLINPUT);
        if (result == WAIT_OBJECT_0 || result == WAIT_FAILED)
            break;
        now = GetTickCount64();
        /* A suspended or descheduled system must have another chance to send a heartbeat. */
        if (now - check > 2000) {
            last = now;
            if (returning)
                returning = now;
        }
        check = now;
        while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE)) {
            if (message.message == WM_HOTKEY && message.wParam == HOTKEY && !paused && !returning) {
                reply('E');
                returning = now;
            }
        }
        if (!PeekNamedPipe(input, NULL, 0, NULL, &available, NULL))
            break;
        if (available) {
            char bytes[64];
            DWORD read = 0;
            if (!ReadFile(input, bytes, min(available, sizeof(bytes)), &read, NULL))
                break;
            for (DWORD i = 0; i < read; ++i) {
                if (bytes[i] == 'Q')
                    goto done;
                if (bytes[i] == 'P') {
                    armed = FALSE;
                    paused = TRUE;
                    returning = 0;
                }
                if (bytes[i] == 'H') {
                    armed = TRUE;
                    paused = FALSE;
                    last = now;
                    if (!reply('A'))
                        goto done;
                }
            }
        }
        if ((returning && now - returning >= RETURN_TIMEOUT) ||
                (armed && now - last >= HEARTBEAT_TIMEOUT)) {
            /* Only our original parent process. Explorer and other apps remain alive. */
            TerminateProcess(parent, 70);
            break;
        }
    }
done:
    UnregisterHotKey(NULL, HOTKEY);
    CloseHandle(parent);
    return 0;
}
