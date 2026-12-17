#define OP_TEST_IMAGE
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
typedef const unsigned char *Bytes;
#include "operation_painter_compat.h"
int wmain(int argc,wchar_t **argv){
    FILE *f=NULL;
    if(argc!=2||_wfopen_s(&f,argv[1],L"rb"))return 1;
    unsigned char h[4096];
    if(fread(h,1,sizeof h,f)!=sizeof h)return 2;
    IMAGE_NT_HEADERS64 *nt=(IMAGE_NT_HEADERS64*)(h+((IMAGE_DOS_HEADER*)h)->e_lfanew);
    unsigned char *buf=calloc(1,nt->OptionalHeader.SizeOfImage);
    if(!buf)return 3;
    memcpy(buf,h,sizeof h);
    Image m={buf,nt->OptionalHeader.SizeOfImage,nt->OptionalHeader.ImageBase};
    IMAGE_SECTION_HEADER *sec=IMAGE_FIRST_SECTION(nt);
    for(int i=0;i<nt->FileHeader.NumberOfSections;i++){
        DWORD n=sec[i].SizeOfRawData;
        if(!at(m,sec[i].VirtualAddress,n)||fseek(f,(long)sec[i].PointerToRawData,SEEK_SET)||
           fread(buf+sec[i].VirtualAddress,1,n,f)!=n)return 4;
    }
    fclose(f);
    if(!compatible(m))return 5;
    ((IMAGE_NT_HEADERS64*)(buf+((IMAGE_DOS_HEADER*)buf)->e_lfanew))->FileHeader.TimeDateStamp^=1234;
    if(!compatible(m))return 6;
    /* Locate the actual validation sites again, so tests also follow a relocated layout. */
    size_t sites[7]={0};
    const unsigned char first[]={0,0,0,0x48,0x41,0x8b,0x48};
    for(int k=0;k<7;k++){
        for(int j=0;j<nt->FileHeader.NumberOfSections&&!sites[k];j++){
            if((sec[j].Characteristics&0xe2000000u)!=(k==0?0x40000000u:k<3?0xc0000000u:0x60000000u))continue;
            size_t len=min(sec[j].SizeOfRawData,sec[j].Misc.VirtualSize);
            Bytes b=at(m,sec[j].VirtualAddress,len);
            if(!b||len<144)continue;
            for(size_t i=0;i<=len-144;i+=k<3?8:1){
                if(k<3?layout(m,b+i,k):(b[i]==first[k]&&code_ok(m,b+i,k))){
                    const int delta[]={50,18,34,3,3,0,0};
                    sites[k]=(size_t)(b+i-m.p)+delta[k];
                    if(k==5)sites[k]=(size_t)(b+i-m.p+79+*(const int*)(b+i+75)+114);
                    if(k==6)sites[k]=(size_t)(b+i-m.p+15+*(const int*)(b+i+11)+82);
                    break;
                }
            }
        }
        if(!sites[k])return 20+k;
    }
    for(int k=0;k<7;k++){
        unsigned char *p=buf+sites[k];
        *p^=1;
        if(compatible(m))return 10+k;
        *p^=1;
    }
    puts("PASS layout, changed timestamp, seven malformed layouts");
    free(buf);
    return 0;
}
