"""Add the opt-in Flashplay backend to an already USB-patched SDL 3.4.4 tree."""
import argparse
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('source', type=Path)
parser.add_argument('--platform', choices=('linux', 'windows'), required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
source = args.source
platform = args.platform
folder = source / 'src/joystick' / platform
for name in ('SDL_flydigi_flashplay.c', 'SDL_flydigi_flashplay_windows.h', 'SDL_flydigi_flashplay_bluez.h'):
    shutil.copyfile(root / 'src/flashplay' / name, folder / name)
p = source / 'src/joystick/SDL_joystick.c'
s = p.read_text()
if 'SDL_FLYDIGI_FLASHPLAY_JoystickDriver' in s:
    raise SystemExit('Flashplay backend already registered; use a clean SDL tree')
needle = 'static SDL_JoystickDriver *SDL_joystick_drivers[] = {'
s = s.replace(needle, '#if defined(SDL_JOYSTICK_LINUX) || defined(SDL_PLATFORM_WINDOWS)\n'
    'extern SDL_JoystickDriver SDL_FLYDIGI_FLASHPLAY_JoystickDriver;\n#endif\n\n' + needle + '\n'
    '#if defined(SDL_JOYSTICK_LINUX) || defined(SDL_PLATFORM_WINDOWS)\n'
    '    &SDL_FLYDIGI_FLASHPLAY_JoystickDriver,\n#endif', 1)
p.write_text(s)
if platform == 'windows':
    shutil.copyfile(root / 'windows/vader5-rumble-log.h', source / 'src/joystick/vader5-rumble-log.h')
    p = source / 'src/joystick/SDL_joystick.c'
    s = p.read_text()
    s = s.replace('#include "SDL_sysjoystick.h"', '#include "SDL_sysjoystick.h"\n#include "vader5-rumble-log.h"', 1)
    s = s.replace('bool SDL_InitJoysticks(void)\n{', 'bool SDL_InitJoysticks(void)\n{\n'
                  '    Vader5_RumbleLog("Diagnostic SDL initialized joystick subsystem");', 1)
    needle = 'result = joystick->driver->Rumble(joystick, low_frequency_rumble, high_frequency_rumble);'
    s = s.replace(needle, '''Vader5_RumbleLog("SDL rumble vid=%04x pid=%04x low=%u high=%u duration=%u",
                             (unsigned)SDL_GetJoystickVendor(joystick), (unsigned)SDL_GetJoystickProduct(joystick),
                             (unsigned)low_frequency_rumble, (unsigned)high_frequency_rumble, (unsigned)duration_ms);
            ''' + needle + '''
            Vader5_RumbleLog("SDL rumble dispatch result=%d %s", result, result ? "" : SDL_GetError());''', 1)
    p.write_text(s)
    (source / 'src/joystick/vader5-rumble-mode.h').write_text('#define VADER5_RUMBLE_BURST 0\n')
    p = source / 'src/joystick/hidapi/SDL_hidapi_rumble.c'
    s = p.read_text().replace('#include "SDL_internal.h"', '#include "SDL_internal.h"\n'
                              '#include "../vader5-rumble-log.h"\n#include "../vader5-rumble-mode.h"', 1)
    start = s.index('            SDL_LockMutex(request->device->dev_lock);')
    end = s.index('            if (request->callback)', start)
    s = s[:start] + '''            const Uint8 *packet = request->data;
            const bool stop = VADER5_RUMBLE_BURST && request->device->vendor_id == 0x37d7 &&
                request->device->product_id == 0x2401 &&
                (request->size == 10 || request->size == 33) &&
                packet[1] == 0x5a && packet[2] == 0xa5 && packet[3] == 0x12 && packet[4] == 6 &&
                !packet[5] && !packet[6] && !packet[7] && !packet[8];
            const int writes = stop ? 3 : 1;
            for (int i = 0; i < writes; ++i) {
                if (i > 0) {
                    // Give the receiver time to resume reading the vendor interface.
                    SDL_Delay(22);
                }
                SDL_LockMutex(request->device->dev_lock);
                if (request->device->dev) {
                    const int written = SDL_hid_write(request->device->dev, request->data, request->size);
                    Vader5_RumbleLog("HID rumble write vid=%04x pid=%04x bytes=%d/%d attempt=%d/%d",
                                     (unsigned)request->device->vendor_id, (unsigned)request->device->product_id,
                                     written, (int)request->size, i + 1, writes);
                }
                SDL_UnlockMutex(request->device->dev_lock);
            }
''' + s[end:]
    p.write_text(s)
    p = source / 'src/joystick/hidapi/SDL_hidapi_flydigi.c'
    s = p.read_text()
    s = s.replace('#ifdef SDL_JOYSTICK_HIDAPI_FLYDIGI\n',
                  '#ifdef SDL_JOYSTICK_HIDAPI_FLYDIGI\n#include "vader5-xinput.h"\n#include "../vader5-rumble-mode.h"\n', 1)
    s = s.replace('return device->vendor_id == USB_VENDOR_FLYDIGI_V2 && device->interface_number == 1;',
                  'return device->vendor_id == USB_VENDOR_FLYDIGI_V2 && '
                  '(device->usage_page == 0xffa0 || (device->usage_page == 0 && device->interface_number == 1));')
    s = s.replace('return SDL_Unsupported();\n#endif\n}\n\nstatic bool HIDAPI_DriverFlydigi_RumbleJoystick',
                  'return SDL_Vader5WindowsRumble(low, high);\n#endif\n}\n\n'
                  'static bool HIDAPI_DriverFlydigi_RumbleJoystick', 1)
    xbox_return = '        return SDL_HIDAPI_Flydigi_SendXboxRumble(low, high);'
    if s.count(xbox_return) != 1:
        raise SystemExit('Missing Vader 5 rumble dispatch; apply the USB patch first')
    s = s.replace(xbox_return, '''        if (!VADER5_RUMBLE_BURST && SDL_GetHintBoolean("SDL_VADER5_XINPUT_RUMBLE", true)) {
            return SDL_HIDAPI_Flydigi_SendXboxRumble(low, high);
        }
        Vader5_RumbleLog("Vader 5 HID rumble selected");
        if (SDL_HIDAPI_Flydigi_UsesUnnumbered32ByteReports(device)) {
            // Report ID zero and the checksummed 0x12 command used by the motor tester.
            Uint8 packet[FLYDIGI_V2_RAW_PACKET_SIZE + 1];
            Uint8 checksum = 0;
            SDL_zeroa(packet);
            packet[1] = FLYDIGI_V2_MAGIC1;
            packet[2] = FLYDIGI_V2_MAGIC2;
            packet[3] = FLYDIGI_V2_HAPTIC_COMMAND;
            packet[4] = 6;
            packet[5] = low;
            packet[6] = high;
            for (int b = 3; b <= 31; ++b) {
                checksum = (Uint8)(checksum + packet[b]);
            }
            packet[32] = checksum;
            return SDL_HIDAPI_SendRumble(device, packet, sizeof(packet)) == sizeof(packet) ||
                   SDL_SetError("Couldn't send Vader 5 HID rumble packet");
        }
        // Numbered reports use SDL's standard rumble command below.''', 1)
    p.write_text(s)
    shutil.copyfile(root / 'windows/vader5-xinput.h', p.parent / 'vader5-xinput.h')
    shim = source / 'src/joystick/windows/SDL_vader5_steam.c'
    shim.write_text('#include "SDL_internal.h"\n#include <SDL3/SDL_joystick.h>\n'
                    '__declspec(dllexport) int SDLCALL SDL_TryLockJoysticks(void) '
                    '{ SDL_LockJoysticks(); return 1; }\n')
    with (source / 'CMakeLists.txt').open('a') as f:
        f.write('\nif(TARGET SDL3-shared)\n'
                '  target_link_libraries(SDL3-shared PRIVATE bluetoothapis setupapi)\nendif()\n')
