#!/usr/bin/env python3
"""Compile selected, unmodified Flydigi driver functions against a synthetic HID transport.
No device access; generated C uses the actual candidate C routines, not rewritten logic.
"""
import re,sys,subprocess
from pathlib import Path
work=Path(__file__).parent
source=Path(sys.argv[1])
text=source.read_text()
# The exact compiled routines are copied verbatim; SDL's OS interfaces and joystick event sinks are stubbed.
methods='''HIDAPI_DriverFlydigi_UpdateDeviceIdentity HIDAPI_DriverFlydigi_SetAvailable HIDAPI_DriverFlydigi_UsesUnnumberedReports HIDAPI_DriverFlydigi_WritePacket GetReply SDL_HIDAPI_Flydigi_CheckNewArchitectureRequest SDL_HIDAPI_Flydigi_SendInfoRequest SDL_HIDAPI_Flydigi_SendAcquireRequest HIDAPI_DriverFlydigi_HandleAcquireResponse SDL_HIDAPI_Flydigi_SendStatusRequest HIDAPI_DriverFlydigi_HandleStatusResponse HIDAPI_DriverFlydigi_HandleArchitectureResponse HIDAPI_DriverFlydigi_HandleIdentityResponse HIDAPI_DriverFlydigi_InitControllerV2 HIDAPI_DriverFlydigi_HandleStatusUpdate VerifyChecksum HIDAPI_DriverFlydigi_HandlePacketV2 HIDAPI_DriverFlydigi_UpdateDevice'''.split()
def extract(name):
    start=re.search(r'^static[^\n]*\b'+name+r'\([^\n]*\)\n\{',text,re.M)
    if not start: raise ValueError(name)
    # Source uses closing braces at column 0 for top-level functions.
    end=text.index('\n}',start.end())+2
    return text[start.start():end]
context=re.search(r'typedef struct\n\{.*?\} SDL_DriverFlydigi_Context;',text,re.S).group()
macros='\n'.join(line for line in text.splitlines() if line.startswith(('#define SENSOR_INTERVAL_', '#define FLYDIGI_')))
enum=re.search(r'typedef enum\s*\{.*?\} SDL_FlyDigiControllerType;',source.with_suffix('.h').read_text(),re.S).group()
header=r'''#define _GNU_SOURCE
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
typedef uint8_t Uint8; typedef uint16_t Uint16; typedef uint64_t Uint64; typedef int16_t Sint16;
typedef struct SDL_Joystick { int unused; } SDL_Joystick;
typedef uint32_t SDL_JoystickID;
typedef struct SDL_HIDAPI_Device { void *context, *dev; const char *name; uint16_t vendor_id, product_id; struct { Uint8 data[16]; } guid; bool unavailable; int num_joysticks; SDL_JoystickID joysticks[1]; } SDL_HIDAPI_Device;
#define USB_PACKET_LENGTH 64
#define USB_VENDOR_FLYDIGI_V1 0x37d6
#define USB_VENDOR_FLYDIGI_V2 0x37d7
#define USB_PRODUCT_FLYDIGI_V2_VADER 0x2401
#define USB_PRODUCT_FLYDIGI_V2_APEX 0x2501
#define USB_PRODUCT_FLYDIGI_V2_APEX6 0x2502
#define SDL_PI_F 3.14159265358979323846f
#define SDL_STANDARD_GRAVITY 9.80665f
#define SDL_NS_PER_SECOND 1000000000ULL
#define DEG2RAD(x) ((float)(x) * (float)(SDL_PI_F / 180.f))
#define LOAD16(A, B) (Sint16)((Uint16)(A) | (((Uint16)(B)) << 8))
#define SDL_memcpy memcpy
#define SDL_memmove memmove
#define SDL_min(a,b) ((a)<(b)?(a):(b))
#define SDL_strcasestr strcasestr
#define SDL_strstr strstr
#define SDL_LogDebug(...) ((void)0)
#define SDL_SetError(...) false
static Uint64 ticks;
static int conn, disc, requests, opened, delays;
static bool active, allowed, legacy_arch, numbered, drop_status;
static int response_delay, fw_low, fw_high;
static int sent[256];
static SDL_Joystick joystick;
static void SDL_Delay(unsigned ms) { ticks += ms; delays++; }
static Uint64 SDL_GetTicks(void) { return ticks; }
static SDL_Joystick *SDL_GetJoystickFromID(SDL_JoystickID id) { (void)id; return opened ? &joystick : NULL; }
static void SDL_RequestJoystickDeviceUpdate(bool force) { (void)force; requests++; }
static void HIDAPI_SetDeviceName(SDL_HIDAPI_Device *d, const char *n) { d->name=n; }
static bool HIDAPI_JoystickConnected(SDL_HIDAPI_Device *d, SDL_JoystickID *id) { (void)id; assert(d->num_joysticks==0); d->num_joysticks=1;d->joysticks[0]=1;conn++;return true; }
static void HIDAPI_JoystickDisconnected(SDL_HIDAPI_Device *d, SDL_JoystickID id) { (void)id;assert(d->num_joysticks==1);d->num_joysticks=0;disc++; }
struct Response { Uint8 bytes[32]; Uint64 at; int size; } queue[64];
static int qhead,qtail;
static void inject(Uint8 cmd) {
  assert(qtail<64); struct Response *r=&queue[qtail++]; memset(r,0,sizeof *r);
  Uint8 *p=r->bytes+(numbered?1:0);
  if(numbered)r->bytes[0]=3;
  p[0]=0x5a;p[1]=0xa5;p[2]=cmd;
  if(cmd==7) {p[3]=legacy_arch?0:1; p[4]=0;}
  if(cmd==1) {p[5]=130;p[6]=legacy_arch?2:1;p[15]=fw_high;p[16]=fw_low;}
  if(cmd==0x10) p[9]=allowed;
  r->at=ticks+response_delay;r->size=32;
}
static int SDL_hid_write(void *d, const Uint8 *b, size_t n) {
  (void)d; assert(n>=5);assert(b[0]==0);assert(b[1]==0x5a && b[2]==0xa5); int cmd=b[3];sent[cmd]++;
  if(active && (cmd==7||cmd==1||(cmd==0x10&&!drop_status))) inject(cmd);
  return (int)n;
}
static int SDL_hid_read_timeout(void *d, Uint8 *b, size_t n, int timeout) {
  (void)d;(void)timeout;
  if(qhead==qtail||queue[qhead].at>ticks)return 0;
  struct Response *r=&queue[qhead++];assert(n>=(size_t)r->size);memcpy(b,r->bytes,r->size);
  if(qhead==qtail)qhead=qtail=0;return r->size;
}
'''
stubs=r'''
static void HIDAPI_DriverFlydigi_HandleInfoResponse(SDL_Joystick *j, SDL_DriverFlydigi_Context *c, Uint8 *b, int n) {(void)j;(void)c;(void)b;(void)n;}
static void HIDAPI_DriverFlydigi_HandleStatePacketV2(SDL_Joystick *j, SDL_DriverFlydigi_Context *c, Uint8 *b, int n) {(void)j;(void)c;(void)b;(void)n;}
static void HIDAPI_DriverFlydigi_HandlePacketV1(SDL_Joystick *j, SDL_DriverFlydigi_Context *c, Uint8*b,int n) {(void)j;(void)c;(void)b;(void)n;}
'''
tests=r'''
static SDL_HIDAPI_Device d;
static SDL_DriverFlydigi_Context ctx;
static void reset(bool on, int delay, bool thirdparty, bool numbered_reply) {
 memset(&d,0,sizeof d); memset(&ctx,0,sizeof ctx); memset(sent,0,sizeof sent);
 ticks=0;conn=disc=requests=opened=delays=0;qhead=qtail=0;active=on;allowed=thirdparty;legacy_arch=false;numbered=numbered_reply;response_delay=delay;drop_status=false;fw_high=0x72;fw_low=0x28;
 d.context=&ctx;ctx.device=&d;d.dev=&d;d.vendor_id=USB_VENDOR_FLYDIGI_V2;d.product_id=USB_PRODUCT_FLYDIGI_V2_VADER;d.name="USB Receiver";
}
static void assert_enhanced(void) { assert(ctx.identified && ctx.new_architecture && ctx.wireless);assert(ctx.firmware_version==0x7228);assert(ctx.deviceID==130);assert(!d.unavailable);assert(d.num_joysticks==1);assert(conn==1);assert(!disc);assert(!strcmp(d.name,"Flydigi Vader 5 Pro"));assert(ctx.has_cz&&ctx.has_lmrm&&ctx.has_circle&&ctx.has_trigger_rumble&&ctx.sensors_supported);assert(d.guid.data[15]==SDL_FLYDIGI_VADER5_PRO); }
int main(void) {
 for(int variant=0;variant<2;variant++) {
  reset(false,0,true,variant);
  assert(HIDAPI_DriverFlydigi_InitControllerV2(&d));assert(!ctx.identified&&d.unavailable&&d.num_joysticks==0);assert(delays==300);assert(sent[7]==1);
  // An unsolicited status response must not expose an unidentified device.
  inject(0x10);assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(!ctx.identified&&d.unavailable&&!conn);assert(sent[7]==2);
  ticks+=500;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(sent[7]==2);
  // The receiver never disconnects: pad wakes later. It is now available via 0x07/0x01.
  active=true;ticks+=500;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(ctx.identified&&d.unavailable&&!conn);assert(sent[1]==1);
  assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert_enhanced();assert(sent[0x10]==1);
  ticks+=2000;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert_enhanced();assert(sent[7]==3);
  printf("receiver-first, numbered=%d: PASS (one native, Vader5 capabilities)\n",variant);

  reset(false,0,true,variant);drop_status=true;
  assert(HIDAPI_DriverFlydigi_InitControllerV2(&d));
  active=true;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));
  assert(ctx.identified && d.unavailable && !conn);
  assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));
  assert(d.unavailable && !conn && sent[0x10]==1);
  ticks+=1000;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));
  assert(d.unavailable && !conn && sent[0x10]==2);
  drop_status=false;ticks+=1000;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert_enhanced();
  printf("receiver wakes, status replies lost then recover, numbered=%d: PASS\n",variant);
  reset(true,0,true,variant);drop_status=true;
  assert(HIDAPI_DriverFlydigi_InitControllerV2(&d));
  assert(ctx.identified && d.unavailable && !conn);
  drop_status=false;ticks+=1000;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert_enhanced();
  printf("pad-first, initial status lost then recover, numbered=%d: PASS\n",variant);
  reset(true,150,true,variant);
  assert(HIDAPI_DriverFlydigi_InitControllerV2(&d));assert_enhanced();assert(delays==450);assert(sent[7]==1);
  printf("already powered, response at 150ms, numbered=%d: PASS\n",variant);
  reset(false,0,false,variant);assert(HIDAPI_DriverFlydigi_InitControllerV2(&d));active=true;
  assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(ctx.identified&&d.unavailable&&!conn);
  // Enabling third-party while identified must cause status query and appearance only then.
  allowed=true;inject(0x11);assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert_enhanced();
  printf("third-party denied/enabled later, numbered=%d: PASS\n",variant);
  reset(false,0,false,variant);assert(HIDAPI_DriverFlydigi_InitControllerV2(&d));active=true;
  assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(ctx.identified&&d.unavailable&&!conn);
  allowed=true;drop_status=true;inject(0x11);assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(d.unavailable&&!conn);
  ticks+=1000;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(d.unavailable&&!conn);
  drop_status=false;ticks+=1000;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert_enhanced();
  printf("third-party enabled, first status response lost, numbered=%d: PASS\n",variant);

  reset(false,0,true,variant);assert(HIDAPI_DriverFlydigi_InitControllerV2(&d));active=true;fw_high=0x70;fw_low=0x01;
  assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(!ctx.identified&&d.unavailable&&!conn);
  fw_high=0x72;fw_low=0x28;ticks+=1000;assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert_enhanced();
  printf("unsupported firmware refused, valid retry, numbered=%d: PASS\n",variant);
 }
 reset(false,0,true,false);
 assert(HIDAPI_DriverFlydigi_InitControllerV2(&d));active=true;legacy_arch=true;
 assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));assert(ctx.identified&&!ctx.new_architecture&&ctx.wireless&&conn==1);
 puts("legacy architecture (wireless mode 2) PASS");
 return 0;
}
'''
output=work/'mock_driver_generated.c'
output.write_text(header+macros+'\n'+enum+'\n'+context+'\n'+stubs+'\n'+'\n\n'.join(extract(n) for n in methods)+'\n'+tests)
subprocess.run(['cc','-std=c11','-O1','-g','-fno-omit-frame-pointer','-o',str(work/'mock_driver'),str(output)],check=True)
subprocess.run([str(work/'mock_driver')],check=True)
