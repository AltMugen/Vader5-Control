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
methods='GetControllerType HIDAPI_DriverFlydigi_UpdateDeviceIdentity HIDAPI_DriverFlydigi_SetAvailable HIDAPI_DriverFlydigi_UsesUnnumberedReports HIDAPI_DriverFlydigi_WritePacket HIDAPI_DriverFlydigi_GetNextInitRequest HIDAPI_DriverFlydigi_SendInfoRequestV1 HIDAPI_DriverFlydigi_SendInfoRequest HIDAPI_DriverFlydigi_SendCheckArchitectureRequest HIDAPI_DriverFlydigi_HandleArchitectureResponse HIDAPI_DriverFlydigi_SendAcquireRequest HIDAPI_DriverFlydigi_HandleAcquireResponse HIDAPI_DriverFlydigi_SendStatusRequest HIDAPI_DriverFlydigi_HandleStatusResponse HIDAPI_DriverFlydigi_HandleIdentityResponse HIDAPI_DriverFlydigi_InitDevice HIDAPI_DriverFlydigi_SendRumbleV1 HIDAPI_DriverFlydigi_SendRumbleV2 HIDAPI_DriverFlydigi_UpdateRumble HIDAPI_DriverFlydigi_SetRumble HIDAPI_DriverFlydigi_RumbleJoystick HIDAPI_DriverFlydigi_RumbleJoystickTriggers HIDAPI_DriverFlydigi_HandleStatusUpdate VerifyChecksum HIDAPI_DriverFlydigi_HandlePacketV2 HIDAPI_DriverFlydigi_IsInputReport HIDAPI_DriverFlydigi_UpdateDevice'.split()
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
#define SDL_memcmp memcmp
#define SDL_max(a,b) ((a)>(b)?(a):(b))
#define SDL_calloc calloc
#define SDL_GetTicksNS() (ticks*1000000ULL)
#define SDL_Unsupported() false
static Uint64 ticks;
static int input_count, last_guide, rumble_count;
static Uint8 motors[4];
static int SDL_HIDAPI_SendRumble(SDL_HIDAPI_Device *d,const Uint8 *b,size_t n){(void)d; assert(n==10); assert(b[3]==0x12); memcpy(motors,b+5,4); rumble_count++;return n;}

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
struct Response { Uint8 bytes[33]; Uint64 at; int size; } queue[64];
static int qhead,qtail;
static void inject(Uint8 cmd) {
  assert(qtail<64); struct Response *r=&queue[qtail++]; memset(r,0,sizeof *r);
  Uint8 *p=r->bytes+(numbered?1:0);
  if(numbered)r->bytes[0]=3;
  p[0]=0x5a;p[1]=0xa5;p[2]=cmd;
  if(cmd==7) {p[3]=legacy_arch?0:1; p[4]=0;}
  if(cmd==1) {p[5]=130;p[6]=legacy_arch?2:1;p[15]=fw_high;p[16]=fw_low;}
  if(cmd==0x10) p[9]=allowed;
  r->at=ticks+response_delay;r->size=32+(numbered?1:0);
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
static void HIDAPI_DriverFlydigi_HandleStatePacketV2(SDL_Joystick *j, SDL_DriverFlydigi_Context *c, Uint8 *b, int n) {(void)j;(void)c;(void)n;input_count++;last_guide=!!(b[14]&8);}
static void HIDAPI_DriverFlydigi_HandlePacketV1(SDL_Joystick *j, SDL_DriverFlydigi_Context *c, Uint8*b,int n) {(void)j;(void)c;(void)b;(void)n;}
'''
tests=r'''
static SDL_HIDAPI_Device d;
static SDL_DriverFlydigi_Context *ctx;
static void reset(bool on, int delay, bool thirdparty, bool numbered_reply, bool oldfirmware) {
 free(d.context); memset(&d,0,sizeof d); memset(sent,0,sizeof sent); memset(motors,0,sizeof motors);
 ticks=0;conn=disc=requests=opened=delays=0;qhead=qtail=0;input_count=last_guide=rumble_count=0;active=on;allowed=thirdparty;legacy_arch=oldfirmware;numbered=numbered_reply;response_delay=delay;drop_status=false;fw_high=oldfirmware?0x71:0x72;fw_low=oldfirmware?0x54:0x28;
 d.dev=&d;d.vendor_id=USB_VENDOR_FLYDIGI_V2;d.product_id=USB_PRODUCT_FLYDIGI_V2_VADER;d.name="USB Receiver";assert(HIDAPI_DriverFlydigi_InitDevice(&d));ctx=d.context;
}
static void run_until(Uint64 to){for(;ticks<=to;ticks+=50) assert(HIDAPI_DriverFlydigi_UpdateDevice(&d));}
static void verify_ready(bool old){assert(ctx->state==FLYDIGI_STATE_READY);assert(d.num_joysticks==1);assert(!d.unavailable);assert(conn==1);assert(!disc);assert(!strcmp(d.name,"Flydigi Vader 5 Pro"));assert(ctx->has_cz&&ctx->has_lmrm&&ctx->has_circle&&ctx->has_trigger_rumble);assert(ctx->enable_checksum==!old);assert(ctx->firmware_version==(old?0x7154:0x7228));}
static void state_packet(bool valid,bool guide,bool numbered_packet,int len){Uint8 p[34]={0};Uint8 *b=p+numbered_packet;b[0]=0x5a;b[1]=0xa5;b[2]=0xef;b[14]=guide?8:0;for(int i=2;i<31;i++)b[31]+=b[i];if(!valid)b[31]^=1;HIDAPI_DriverFlydigi_HandlePacketV2(&joystick,ctx,p,len+numbered_packet);}
int main(void){
 for(int n=0;n<2;n++){
  reset(false,150,true,n,false);run_until(5000);assert(d.unavailable&&!conn);active=true;run_until(11000);verify_ready(false);printf("late receiver, numbered=%d PASS\n",n);
  reset(true,200,true,n,false);drop_status=true;run_until(5000);assert(d.unavailable&&!conn);drop_status=false;run_until(10500);verify_ready(false);printf("lost status recovery, numbered=%d PASS\n",n);
  reset(true,0,false,n,false);run_until(1000);assert(!conn&&d.unavailable);allowed=true;inject(0x11);run_until(1500);verify_ready(false);printf("third party denied/enabled, numbered=%d PASS\n",n);
  reset(true,0,true,n,false);run_until(1000);verify_ready(false);state_packet(false,true,n,32);assert(!input_count);state_packet(true,true,n,32);assert(input_count==1&&last_guide);state_packet(true,false,n,32);assert(input_count==2&&!last_guide);state_packet(false,true,n,30);assert(input_count==2);printf("V2 checksum and Guide, numbered=%d PASS\n",n);
  reset(true,0,true,n,true);run_until(1000);verify_ready(true);state_packet(false,true,n,32);assert(input_count==1&&last_guide);state_packet(false,false,n,31);assert(input_count==2&&!last_guide);printf("7.1.5.4 no checksum, numbered=%d PASS\n",n);
 }
 reset(true,0,true,false,false);run_until(1000);verify_ready(false);ticks=2000;assert(HIDAPI_DriverFlydigi_RumbleJoystick(&d,&joystick,0x8000,0x4000));assert(rumble_count==1&&motors[0]==128&&motors[1]==64);ticks+=10;assert(HIDAPI_DriverFlydigi_RumbleJoystickTriggers(&d,&joystick,0x5000,0x2000));assert(rumble_count==1);ticks+=10;assert(HIDAPI_DriverFlydigi_RumbleJoystick(&d,&joystick,0,0));assert(HIDAPI_DriverFlydigi_RumbleJoystickTriggers(&d,&joystick,0,0));assert(rumble_count==1);ticks=2049;assert(HIDAPI_DriverFlydigi_UpdateRumble(ctx));assert(rumble_count==1);ticks=2050;assert(HIDAPI_DriverFlydigi_UpdateRumble(ctx));assert(rumble_count==2&&motors[2]==80&&motors[3]==32);ticks=2100;assert(HIDAPI_DriverFlydigi_UpdateRumble(ctx));assert(rumble_count==3&&!motors[0]&&!motors[1]&&!motors[2]&&!motors[3]);puts("50ms rumble cap, latest stop PASS");free(d.context);return 0;
}
'''
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    output=Path(tmp)/'driver.c'; executable=Path(tmp)/'driver';output.write_text(header+macros+'\n'+enum+'\n'+context+'\n'+stubs+'\n'+'\n'.join(extract(m) for m in methods)+'\n'+tests)
    subprocess.run(['cc','-std=c11','-O1','-g','-fno-omit-frame-pointer','-fsanitize=undefined','-fsanitize-undefined-trap-on-error','-o',str(executable),str(output)],check=True)
    subprocess.run([str(executable)],check=True)
