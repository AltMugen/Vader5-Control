"""Compile the actual new SDL claim/open/close logic with a synthetic HID device.

Usage: python tools/check-tester-sdl-claim.py <patched SDL source file>
No physical device or SDL runtime is involved.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

source = Path(sys.argv[1]).read_text()

def function(name):
    start = source.index(name)
    end = source.index('\n}', start) + 2
    return source[start:end]

send = function('static bool SDL_HIDAPI_Flydigi_SendAcquireRequest(')
close = function('static void HIDAPI_DriverFlydigi_CloseJoystick(')
start = source.index('    SDL_zeroa(ctx->last_state);', source.index('static bool HIDAPI_DriverFlydigi_OpenJoystick('))
end = source.index('    // Initialize the joystick capabilities', start)
open_body = source[start:end]
header = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t Uint8;
#define SDL_zeroa(a) memset(a,0,sizeof(a))
#define SDL_memcpy memcpy
#define SDL_memcmp memcmp
#define SDL_strlen strlen
#define SDL_AssertJoysticksLocked() ((void)0)
#define FLYDIGI_V2_CMD_REPORT_ID 0x05
#define FLYDIGI_V2_MAGIC1 0x5a
#define FLYDIGI_V2_MAGIC2 0xa5
#define FLYDIGI_V2_ACQUIRE_CONTROLLER_COMMAND 0x1c
#define USB_VENDOR_FLYDIGI_V2 0x37d7
#define USB_PRODUCT_FLYDIGI_V2_VADER 0x2401
#define USB_PACKET_LENGTH 32
typedef struct { char tester_owner[21]; bool tester_claim_attempted; int firmware_version, next_heartbeat; Uint8 last_state[32]; } SDL_DriverFlydigi_Context;
typedef struct { void *context, *dev; int vendor_id, product_id, sent, releases; unsigned char claim[20], last[32]; } SDL_HIDAPI_Device;
typedef int SDL_Joystick;
static const char *hint;
static const char *SDL_GetHint(const char *key) { assert(strcmp(key,"SDL_VADER5_TESTER_OWNER")==0); return hint; }
static bool SDL_SetError(const char *message) { (void)message; return false; }
static int SDL_HIDAPI_Flydigi_WritePacket(SDL_HIDAPI_Device *d,const Uint8 *packet,size_t size) {
    assert(size==32 && packet[3]==0x1c && packet[4]==23);
    d->sent++;memcpy(d->last,packet,32);
    if(packet[5]) { if(!d->claim[0] || !memcmp(d->claim,packet+6,20))memcpy(d->claim,packet+6,20); }
    else { d->releases++;if(!memcmp(d->claim,packet+6,20))memset(d->claim,0,20); }
    return 32;
}
static bool GetReply(SDL_HIDAPI_Device *d,Uint8 command,Uint8 *data,size_t length) {(void)d;(void)data;(void)length;assert(command==0x1c);return true;}
"""
main = r"""
int main(void) {
    SDL_DriverFlydigi_Context ctx={.firmware_version=0x7228};
    SDL_HIDAPI_Device d={.context=&ctx,.dev=&ctx,.vendor_id=0x37d7,.product_id=0x2401};
    const char *own="V5T-0123456789abcdef";
    const char *other="V5T-abcdef0123456789";
    hint=own;open_test(&d);assert(!memcmp(ctx.tester_owner,own,20));
    HIDAPI_DriverFlydigi_CloseJoystick(&d,NULL);assert(d.sent==0); // never acquired
    open_test(&d);assert(SDL_HIDAPI_Flydigi_SendAcquireRequest(&d,true));assert(!memcmp(d.claim,own,20));
    hint=other; // changing hint cannot change captured token
    HIDAPI_DriverFlydigi_CloseJoystick(&d,NULL);assert(d.releases==1 && !d.claim[0]&&!memcmp(d.last+6,own,20));
    hint=own;open_test(&d);memcpy(d.claim,other,20);SDL_HIDAPI_Flydigi_SendAcquireRequest(&d,true);
    HIDAPI_DriverFlydigi_CloseJoystick(&d,NULL);assert(d.releases==2 && !memcmp(d.claim,other,20));
    memset(d.claim,0,20);hint=NULL;open_test(&d);SDL_HIDAPI_Flydigi_SendAcquireRequest(&d,true);
    HIDAPI_DriverFlydigi_CloseJoystick(&d,NULL);assert(d.releases==2&&!memcmp(d.claim,"SDL",3));
    hint=own;ctx.firmware_version=0x7154;open_test(&d);SDL_HIDAPI_Flydigi_SendAcquireRequest(&d,true);
    HIDAPI_DriverFlydigi_CloseJoystick(&d,NULL);assert(d.releases==2);
    ctx.firmware_version=0x7228;d.product_id=0x2402;open_test(&d);SDL_HIDAPI_Flydigi_SendAcquireRequest(&d,true);
    HIDAPI_DriverFlydigi_CloseJoystick(&d,NULL);assert(d.releases==2);
    d.product_id=0x2401;hint="V5T-INVALIDinvalid00";open_test(&d);SDL_HIDAPI_Flydigi_SendAcquireRequest(&d,true);
    HIDAPI_DriverFlydigi_CloseJoystick(&d,NULL);assert(d.releases==2);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as directory:
    c=Path(directory)/'test.c'; exe=Path(directory)/'test'
    c.write_text(header + send + "\nstatic void open_test(SDL_HIDAPI_Device *device) { SDL_DriverFlydigi_Context *ctx=device->context;\n" + open_body + "\n}\n" + close + main)
    subprocess.run(['cc','-std=c11','-Wall','-Werror',str(c),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
print('PASS exact SDL driver claim/release functions: scoped token, rejected foreign owner, no release of default/old/other device.')
