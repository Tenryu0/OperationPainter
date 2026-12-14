/* Operation Painter settings and bounded logging. No UE4SS log settings or game state. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>
#include "operation_painter_model.h"

static const wchar_t section[]=L"Aircraft",key[]=OP_PREF_KEY;
#ifdef OP_FIVE
static const wchar_t *const values[]={L"",L"I",L"II",L"III",L"IV",L"V"};
enum { FAILED_PREF=6, LOG_CAP=256*1024, LINE_CAP=512 };
#else
static const wchar_t *const values[]={L"",L"I",L"II",L"III",L"IV"};
enum { FAILED_PREF=5, LOG_CAP=256*1024, LINE_CAP=512 };
#endif
static const wchar_t app[]=L"OperationPainter",ini[]=L"OperationPainter_selection.ini";

/* 1 = regular file, 0 = not present, -1 = unsafe or inaccessible. */
static int existing(const wchar_t *path) {
    DWORD a=GetFileAttributesW(path);
    if(a==INVALID_FILE_ATTRIBUTES)return GetLastError()==ERROR_FILE_NOT_FOUND?0:-1;
    return (a&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT))?-1:1;
}
static int locate(wchar_t *dir,wchar_t *path,const wchar_t *folder,const wchar_t *file,int create){
    wchar_t local[MAX_PATH];
    DWORD n=GetEnvironmentVariableW(L"LOCALAPPDATA",local,MAX_PATH);
    if(n<3||n>MAX_PATH-64||local[1]!=L':'||local[2]!=L'\\')return -1;
    if(swprintf_s(dir,MAX_PATH,L"%ls\\%ls",local,folder)<0||
       swprintf_s(path,MAX_PATH,L"%ls\\%ls",dir,file)<0)return -1;
    if(create&&!CreateDirectoryW(dir,NULL)&&GetLastError()!=ERROR_ALREADY_EXISTS)return -1;
    DWORD a=GetFileAttributesW(dir);
    if(a==INVALID_FILE_ATTRIBUTES)return !create&&GetLastError()==ERROR_FILE_NOT_FOUND?0:-1;
    if(!(a&FILE_ATTRIBUTE_DIRECTORY)||(a&FILE_ATTRIBUTE_REPARSE_POINT))return -1;
    return existing(path);
}
static int read_value(const wchar_t *path,const wchar_t *field){
    wchar_t s[16];
    GetPrivateProfileStringW(section,field,L"<absent>",s,16,path);
    if(!wcscmp(s,L"<absent>"))return 0;
    for(int i=1;i<=4;i++)if(!wcscmp(s,values[i]))return i;
#ifdef OP_FIVE
    if(!wcscmp(s,values[5]))return 5;
#endif
    return FAILED_PREF;
}
static int prior(void){
#if OP_LEGACY
    /* The old two-option black/gold selection became option IV in 0.9.5. */
    wchar_t dir[MAX_PATH],path[MAX_PATH];
    int exists=locate(dir,path,L"PainterSNII",L"selection.ini",0);
    if(exists<0)return FAILED_PREF;
    if(exists){
        int old=read_value(path,OP_PREF_KEY L"_4");
#ifdef OP_FIVE
        if(old>4)return FAILED_PREF;
#endif
        if(old)return old;
        old=read_value(path,key);
        if(old==2)return 4;
        if(old>2)return FAILED_PREF;
    }
#endif
    return 1;
}
static int preference(int mode){
    wchar_t dir[MAX_PATH],path[MAX_PATH],tmp[MAX_PATH];
    int exists=locate(dir,path,app,ini,mode!=0);
    if(exists<0)return FAILED_PREF;
    if(!mode){
        int value=exists?read_value(path,key):0;
        return value?value:prior();
    }
    if(!GetTempFileNameW(dir,L"OP",0,tmp))return FAILED_PREF;
    if((!exists||CopyFileW(path,tmp,FALSE)) &&
       WritePrivateProfileStringW(section,key,values[mode],tmp) &&
       read_value(tmp,key)==mode && MoveFileExW(tmp,path,MOVEFILE_WRITE_THROUGH|MOVEFILE_REPLACE_EXISTING)){
        return read_value(path,key)==mode?mode:FAILED_PREF;
    }
    DeleteFileW(tmp); /* only the unique temporary file created above */
    return FAILED_PREF;
}
/* Lua supplies (-1, highest slot, ..., 1). The first argument is the error result. */
__declspec(dllexport) int painter_read(void *state){(void)state;return preference(0);}
__declspec(dllexport) int painter_original(void *state){(void)state;return preference(1);}
__declspec(dllexport) int painter_second(void *state){(void)state;return preference(2);}
__declspec(dllexport) int painter_third(void *state){(void)state;return preference(3);}
__declspec(dllexport) int painter_fourth(void *state){(void)state;return preference(4);}
#ifdef OP_FIVE
__declspec(dllexport) int painter_fifth(void *state){(void)state;return preference(5);}
#endif
__declspec(dllexport) int painter_diagnostic(void *state){
    (void)state;
    wchar_t dir[MAX_PATH],path[MAX_PATH];
    return locate(dir,path,app,ini,0)==1&&GetPrivateProfileIntW(L"Logging",L"Diagnostic",0,path)==1?2:1;
}

static int rotate(const wchar_t *path){
    wchar_t files[4][MAX_PATH];
    if(wcscpy_s(files[0],MAX_PATH,path))return 0;
    for(int i=1;i<=3;i++){
        if(swprintf_s(files[i],MAX_PATH,L"%ls.%d",path,i)<0||existing(files[i])<0)return 0;
    }
    for(int i=3;i>0;i--){
        int present=existing(files[i-1]);
        if(present<0||(present&&!MoveFileExW(files[i-1],files[i],MOVEFILE_REPLACE_EXISTING)))return 0;
    }
    return 1;
}
static void append(const char *line,size_t length){
    static ULONGLONG start;
    static unsigned count;
    ULONGLONG now=GetTickCount64();
    if(now-start>=1000){start=now;count=0;}
    if(count>=32)return;
    ++count;
    wchar_t dir[MAX_PATH],path[MAX_PATH];
    if(locate(dir,path,app,L"OperationPainter_runtime.log",1)<0)return;
    SYSTEMTIME t;
    GetLocalTime(&t);
    char record[LINE_CAP+40];
    int prefix=sprintf_s(record,sizeof(record),"[%04d-%02d-%02d %02d:%02d:%02d] ",
                         t.wYear,t.wMonth,t.wDay,t.wHour,t.wMinute,t.wSecond);
    if(prefix<=0||(size_t)prefix+length+2>sizeof(record))return;
    for(size_t j=0;j<length;j++)record[prefix+j]=((unsigned char)line[j]<32)?' ':line[j];
    memcpy(record+prefix+length,"\r\n",2);
    DWORD len=(DWORD)(prefix+length+2);
    for(int i=0;i<2;i++){
        HANDLE h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,NULL,OPEN_ALWAYS,FILE_FLAG_OPEN_REPARSE_POINT,NULL);
        if(h==INVALID_HANDLE_VALUE)return;
        BY_HANDLE_FILE_INFORMATION file;
        if(!GetFileInformationByHandle(h,&file)||file.nNumberOfLinks!=1||
           (file.dwFileAttributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT))||
           file.nFileSizeHigh||file.nFileSizeLow>LOG_CAP){
            CloseHandle(h);return;
        }
        if(file.nFileSizeLow<=LOG_CAP-len){
            LARGE_INTEGER zero={0};
            DWORD written=0;
            if(SetFilePointerEx(h,zero,NULL,FILE_END))WriteFile(h,record,len,&written,NULL);
            CloseHandle(h);return;
        }
        CloseHandle(h);
        if(i||!rotate(path))return;
    }
}
static SRWLOCK log_lock=SRWLOCK_INIT;
/* Only integer payload chunks use the existing x64 Lua 5.4 ABI. The original
 * Lua string is never dereferenced. The output path is fixed inside the DLL. */
typedef struct { int64_t value; uint8_t tag,padding[7]; } Argument;
_Static_assert(sizeof(Argument)==16,"Lua TValue layout");
__declspec(dllexport) int painter_log(const unsigned char *L){
    char line[LINE_CAP];
    size_t len;
    __try {
        if(!L)return 0;
        const Argument *top=*(const Argument*const*)(L+16);
        const unsigned char *ci=*(const unsigned char*const*)(L+32);
        if(!top||!ci)return 0;
        const Argument *args=*(const Argument*const*)ci+1;
        if(args+4>top||args+3+LINE_CAP/8<top)return 0;
        if((args[0].tag&15)!=4||args[1].tag!=3||args[1].value!=0x4f504c47||
           args[2].tag!=3||args[2].value<=0||args[2].value>LINE_CAP)return 0;
        len=(size_t)args[2].value;
        size_t chunks=(len+7)/8;
        if(args+3+chunks!=top)return 0;
        for(size_t i=0;i<chunks;i++){
            if(args[3+i].tag!=3)return 0;
            memcpy(line+8*i,&args[3+i].value,8);
        }
    } __except(EXCEPTION_EXECUTE_HANDLER) {return 0;}
    if(TryAcquireSRWLockExclusive(&log_lock)){
        append(line,len);
        ReleaseSRWLockExclusive(&log_lock);
    }
    return 0;
}
