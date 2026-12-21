#include <winsock2.h>
#include <windows.h>
#include <ntddscsi.h>
#include <ntddstor.h>
#include <ntdddisk.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

void *p_JL_getUfwCrc, *p_JL_getUfwDataCrc, *p_JL_getUfwPidVid;
void *p_JL_loadUfwData, *p_JL_queryDevicePidVid, *p_JL_upgradeDevice;
static HANDLE target = INVALID_HANDLE_VALUE;
static const uint32_t magic = 0x4a4c4252;
static unsigned char bridge_token[16] = {
    'F','5','-','B','R','2','3','-','8','-','1','.','3','!','\0','\0'
};
static unsigned short bridge_port = 37421;
static char bridge_drive = 'D';
typedef HANDLE (WINAPI *OpenA)(LPCSTR,DWORD,DWORD,LPSECURITY_ATTRIBUTES,DWORD,DWORD,HANDLE);
typedef HANDLE (WINAPI *OpenW)(LPCWSTR,DWORD,DWORD,LPSECURITY_ATTRIBUTES,DWORD,DWORD,HANDLE);
typedef BOOL (WINAPI *Ioctl)(HANDLE,DWORD,LPVOID,DWORD,LPVOID,DWORD,LPDWORD,LPOVERLAPPED);
static OpenA orig_a; static OpenW orig_w; static Ioctl orig_ioctl;
#pragma pack(push,1)
struct Request { uint32_t magic; unsigned char token[16]; uint8_t dir, cdb_len, reserved[2]; uint32_t size,timeout; uint8_t cdb[16]; };
struct Reply { uint32_t magic, error, status, size, sense_size; };
#pragma pack(pop)

static unsigned char hex_nibble(char c)
{
    if (c >= '0' && c <= '9') return (unsigned char)(c - '0');
    if (c >= 'a' && c <= 'f') return (unsigned char)(c - 'a' + 10);
    if (c >= 'A' && c <= 'F') return (unsigned char)(c - 'A' + 10);
    return 0xff;
}

static void load_environment(void)
{
    char value[128];
    DWORD n = GetEnvironmentVariableA("VADER5_BRIDGE_PORT", value, sizeof(value));
    if (n > 0 && n < sizeof(value)) {
        long parsed = strtol(value, NULL, 10);
        if (parsed > 0 && parsed <= 65535) bridge_port = (unsigned short)parsed;
    }
    n = GetEnvironmentVariableA("VADER5_BRIDGE_TOKEN", value, sizeof(value));
    if (n == 32) {
        unsigned char tmp[16];
        int ok = 1;
        for (int i = 0; i < 16; ++i) {
            unsigned char hi = hex_nibble(value[i * 2]);
            unsigned char lo = hex_nibble(value[i * 2 + 1]);
            if (hi > 15 || lo > 15) { ok = 0; break; }
            tmp[i] = (unsigned char)((hi << 4) | lo);
        }
        if (ok) memcpy(bridge_token, tmp, sizeof(tmp));
    }
    n = GetEnvironmentVariableA("VADER5_BRIDGE_DRIVE", value, sizeof(value));
    if (n == 1 && ((value[0] >= 'A' && value[0] <= 'Z') || (value[0] >= 'a' && value[0] <= 'z'))) {
        bridge_drive = (value[0] >= 'a' && value[0] <= 'z') ? (char)(value[0] - ('a' - 'A')) : value[0];
    }
}

static int transfer(SOCKET s, void *data, size_t n, int send_mode)
{
    char *p=data;
    while(n) {
        int count=send_mode ? send(s,p,(int)n,0) : recv(s,p,(int)n,0);
        if(count<=0)return 0;
        p+=count; n-=count;
    }
    return 1;
}

static BOOL scsi(unsigned char *cdb, unsigned n, unsigned dir, void *data,
                 DWORD size, DWORD timeout, struct Reply *r, unsigned char sense[256]) {
    if(n>16 || size>1048576 || dir>2) return FALSE;
    WSADATA wsa; if(WSAStartup(MAKEWORD(2,2),&wsa))return FALSE;
    SOCKET s=socket(AF_INET,SOCK_STREAM,IPPROTO_TCP);
    struct sockaddr_in addr={0};
    addr.sin_family=AF_INET; addr.sin_port=htons(bridge_port); addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    struct Request req={0}; req.magic=magic; memcpy(req.token,bridge_token,16); req.dir=(uint8_t)dir; req.cdb_len=(uint8_t)n;
    req.size=size; req.timeout=timeout; memcpy(req.cdb,cdb,n);
    fprintf(stderr,"SCSI bridge call dir=%u n=%u size=%lu port=%u\n",dir,n,(unsigned long)size,(unsigned)bridge_port);fflush(stderr);
    BOOL ok=s!=INVALID_SOCKET && !connect(s,(struct sockaddr *)&addr,sizeof(addr))
        && transfer(s,&req,sizeof(req),1)
        && (dir!=0 || !size || transfer(s,data,size,1))
        && transfer(s,r,sizeof(*r),0) && r->magic==magic && r->size<=size && r->sense_size<=256
        && (!r->sense_size || transfer(s,sense,r->sense_size,0))
        && (dir!=1 || !r->size || transfer(s,data,r->size,0));
    if(s!=INVALID_SOCKET)closesocket(s);
    WSACleanup();
    if(!ok || r->error) { fprintf(stderr,"SCSI bridge failed ok=%d error=%lu wsa=%d\n",ok,(unsigned long)r->error,WSAGetLastError()); fflush(stderr); SetLastError(ERROR_IO_DEVICE); return FALSE; }
    return TRUE;
}

static int is_raw_a(const char *p)
{
    return p && strlen(p)==6 && p[0]==92 && p[1]==92 && (p[2]=='.' || p[2]=='?') &&
           p[3]==92 && p[5]==':' && (p[4]==bridge_drive || p[4]==bridge_drive + ('a'-'A'));
}
static int is_raw_w(const wchar_t *p)
{
    wchar_t upper=(wchar_t)bridge_drive, lower=(wchar_t)(bridge_drive + ('a'-'A'));
    return p && wcslen(p)==6 && p[0]==92 && p[1]==92 && (p[2]==L'.' || p[2]==L'?') &&
           p[3]==92 && p[5]==L':' && (p[4]==upper || p[4]==lower);
}
static HANDLE WINAPI hook_a(LPCSTR path,DWORD a,DWORD b,LPSECURITY_ATTRIBUTES c,DWORD d,DWORD e,HANDLE f) {
    fprintf(stderr,"CreateFileA %s\n",path); fflush(stderr);
    if(is_raw_a(path)){
        if(target!=INVALID_HANDLE_VALUE) CloseHandle(target);
        target=CreateEventA(NULL,FALSE,FALSE,NULL);return target;
    }
    if(path && path[0]=='\\' && path[1]=='\\' && (path[2]=='.' || path[2]=='?') && path[3]=='\\') {
        SetLastError(ERROR_FILE_NOT_FOUND); return INVALID_HANDLE_VALUE;
    }
    return orig_a(path,a,b,c,d,e,f);
}
static HANDLE WINAPI hook_w(LPCWSTR path,DWORD a,DWORD b,LPSECURITY_ATTRIBUTES c,DWORD d,DWORD e,HANDLE f) {
    fwprintf(stderr,L"CreateFileW %ls\n",path); fflush(stderr);
    if(is_raw_w(path)){
        if(target!=INVALID_HANDLE_VALUE) CloseHandle(target);
        target=CreateEventA(NULL,FALSE,FALSE,NULL);return target;
    }
    if(path && path[0]=='\\' && path[1]=='\\' && (path[2]==L'.' || path[2]==L'?') && path[3]=='\\') {
        SetLastError(ERROR_FILE_NOT_FOUND); return INVALID_HANDLE_VALUE;
    }
    return orig_w(path,a,b,c,d,e,f);
}
static BOOL WINAPI hook_ioctl(HANDLE h,DWORD code,LPVOID in,DWORD insz,LPVOID out,DWORD outsz,LPDWORD ret,LPOVERLAPPED ov) {
    fprintf(stderr,"DeviceIoControl %lx target=%d in=%lu out=%lu\n",(unsigned long)code,h==target,(unsigned long)insz,(unsigned long)outsz);fflush(stderr);
    if(h!=target || target==INVALID_HANDLE_VALUE)return orig_ioctl(h,code,in,insz,out,outsz,ret,ov);
    if(ret)*ret=0;
    if(code==IOCTL_STORAGE_QUERY_PROPERTY && out && outsz>=8){
        unsigned char inquiry[36]={0}, sense[256]={0}, cdb[6]={0x12,0,0,0,36,0};
        struct Reply r={0};
        if(!scsi(cdb,6,1,inquiry,36,5,&r,sense) || r.status || r.size<36 ||
           memcmp(inquiry+8,"BR23",4) || memcmp(inquiry+16,"UBOOT",5))return FALSE;
        unsigned char raw[96]={0};
        STORAGE_DEVICE_DESCRIPTOR *p=(STORAGE_DEVICE_DESCRIPTOR *)raw;
        p->Version=sizeof(*p);p->Size=74;p->DeviceType=inquiry[0]&31;
        p->RemovableMedia=(inquiry[1]&128)!=0;p->BusType=BusTypeUsb;
        p->VendorIdOffset=40;p->ProductIdOffset=49;p->ProductRevisionOffset=66;
        memcpy(raw+40,inquiry+8,8);memcpy(raw+49,inquiry+16,16);memcpy(raw+66,inquiry+32,4);
        DWORD len=p->Size<outsz?p->Size:outsz;memcpy(out,raw,len);if(ret)*ret=len;return TRUE;
    }
    if(code==IOCTL_SCSI_PASS_THROUGH_DIRECT && in && insz>=sizeof(SCSI_PASS_THROUGH_DIRECT) && ((!out && !outsz) || (out && outsz>=sizeof(SCSI_PASS_THROUGH_DIRECT)))){
        SCSI_PASS_THROUGH_DIRECT req=*(SCSI_PASS_THROUGH_DIRECT*)in;
        if(!out){out=in;outsz=insz;}
        struct Reply r={0}; unsigned char sense[256]={0};
        if(!scsi(req.Cdb,req.CdbLength,req.DataIn,req.DataBuffer,req.DataTransferLength,req.TimeOutValue,&r,sense))return FALSE;
        SCSI_PASS_THROUGH_DIRECT *res=out;*res=req;
        res->ScsiStatus=(UCHAR)r.status;res->DataTransferLength=r.size;res->SenseInfoLength=(UCHAR)r.sense_size;
        DWORD total=sizeof(*res);
        if(r.sense_size && req.SenseInfoOffset>=sizeof(*res) && req.SenseInfoOffset+r.sense_size<=outsz){
            memcpy((char*)out+req.SenseInfoOffset,sense,r.sense_size);total=req.SenseInfoOffset+r.sense_size;
        }
        if(ret)*ret=total;
        return TRUE;
    }
    if(code==IOCTL_STORAGE_CHECK_VERIFY || code==IOCTL_STORAGE_CHECK_VERIFY2)return TRUE;
    SetLastError(ERROR_INVALID_FUNCTION);return FALSE;
}
static void patch(HMODULE mod,const char *name,void *replacement,void **original) {
    unsigned char *base=(unsigned char*)mod;
    IMAGE_DOS_HEADER *dos=(IMAGE_DOS_HEADER*)base;
    IMAGE_NT_HEADERS *nt=(IMAGE_NT_HEADERS*)(base+dos->e_lfanew);
    IMAGE_IMPORT_DESCRIPTOR *imp=(IMAGE_IMPORT_DESCRIPTOR*)(base+nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress);
    for(;imp->Name;imp++){
        if(_stricmp((const char*)(base+imp->Name),"KERNEL32.dll"))continue;
        IMAGE_THUNK_DATA *names=(IMAGE_THUNK_DATA*)(base+imp->OriginalFirstThunk);
        IMAGE_THUNK_DATA *iat=(IMAGE_THUNK_DATA*)(base+imp->FirstThunk);
        for(int i=0;names[i].u1.AddressOfData;i++){
            if(names[i].u1.Ordinal&IMAGE_ORDINAL_FLAG)continue;
            IMAGE_IMPORT_BY_NAME *n=(IMAGE_IMPORT_BY_NAME*)(base+names[i].u1.AddressOfData);
            if(strcmp((const char*)n->Name,name))continue;
            DWORD old;
            if(VirtualProtect(&iat[i].u1.Function,sizeof(void*),PAGE_READWRITE,&old)){
                *original=(void*)(uintptr_t)iat[i].u1.Function;
                iat[i].u1.Function=(ULONG_PTR)replacement;
                VirtualProtect(&iat[i].u1.Function,sizeof(void*),old,&old);
            }
            return;
        }
    }
}
BOOL WINAPI DllMain(HINSTANCE self,DWORD reason,LPVOID unused){
    if(reason!=DLL_PROCESS_ATTACH)return TRUE;
    DisableThreadLibraryCalls(self);
    load_environment();
    char path[MAX_PATH]; DWORD n=GetModuleFileNameA(self,path,sizeof(path));
    if(!n || n>=sizeof(path))return FALSE;
    char *slash=strrchr(path,'\\');if(!slash)return FALSE;
    strcpy(slash+1,"jl_firmware_upgrade_x64.orig.dll");
    HMODULE mod=LoadLibraryA(path);if(!mod)return FALSE;
    p_JL_getUfwCrc=GetProcAddress(mod,"JL_getUfwCrc");p_JL_getUfwDataCrc=GetProcAddress(mod,"JL_getUfwDataCrc");
    p_JL_getUfwPidVid=GetProcAddress(mod,"JL_getUfwPidVid");p_JL_loadUfwData=GetProcAddress(mod,"JL_loadUfwData");
    p_JL_queryDevicePidVid=GetProcAddress(mod,"JL_queryDevicePidVid");p_JL_upgradeDevice=GetProcAddress(mod,"JL_upgradeDevice");
    patch(mod,"CreateFileA",hook_a,(void**)&orig_a);
    patch(mod,"CreateFileW",hook_w,(void**)&orig_w);
    patch(mod,"DeviceIoControl",hook_ioctl,(void**)&orig_ioctl);
    return orig_a && orig_w && orig_ioctl;
}
