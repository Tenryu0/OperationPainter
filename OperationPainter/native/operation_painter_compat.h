/* Read-only AC8 layout checks. Hints only accelerate the search. No calls to game addresses. */
#include <string.h>
typedef struct {Bytes p; size_t size; uintptr_t va;} Image;
static Bytes at(Image m, uintptr_t r,size_t n){
    return r<m.size && n<=m.size-r ? m.p+r:NULL;
}
static Bytes ref_at(Image m,Bytes p,size_t n){
    uintptr_t v; memcpy(&v,p,sizeof v);
    return v>=m.va?at(m,v-m.va,n):NULL;
}
static int named(Image m,Bytes p,const char *name){
    size_t n=strlen(name)+1;
    Bytes s=ref_at(m,p,n);
    return s&&!memcmp(s,name,n);
}
static int field_ok(Image m,Bytes p,const char *name,int type,int off){
    return p && named(m,p,name) && *(const DWORD*)(p+24)==(DWORD)type &&
      *(const DWORD*)(p+28)==0x45 && *(const WORD*)(p+50)==off;
}
static int layout(Image m,Bytes p,int kind){
    Bytes a;
    if(kind==0)return field_ok(m,p,"SkinDataMap_",0x17,0x2a8);
    if(kind==1){
        if(!named(m,p,"LiveSkinDataTable")||*(const WORD*)(p+18)!=0xf8)return 0;
        a=ref_at(m,p+8,32);
        return a && field_ok(m,ref_at(m,a,52),"SkinID",3,8) &&
            field_ok(m,ref_at(m,a+24,52),"DecalMaterialRef",0x10,0x30);
    }
    if(!named(m,p,"OnCompleteLoadDecal")||*(const DWORD*)(p+32)!=0x180004)return 0;
    a=ref_at(m,p+24,32);
    return a && field_ok(m,ref_at(m,a+8,52),"RequestID",0x1e,0) &&
      field_ok(m,ref_at(m,a+16,52),"LoadedObjects",0x12,0) &&
      field_ok(m,ref_at(m,a+24,52),"LoadedObjects",0x16,8) &&
      *(const uint64_t*)(ref_at(m,a+24,52)+16)==0x10000008000182ULL;
}
#define EQ(q,s) (!memcmp((q),(s),sizeof(s)-1))
static int code_ok(Image m,Bytes p,int k){
    Bytes q;
    if(k==3)return EQ(p,"\x48\x69\xc0\xb8\x01\0\0\x48\x03\x81\x90\x06\0\0") &&
        EQ(p+31,"\x0f\xb7\x91\x88\x06\0\0");
    if(k==4)return EQ(p,"\x41\x83\x78\x08\0\x0f\x84") &&
        EQ(p+11,"\x49\x8b\0\x48\x89\x7c\x24\x30\x48\x8b\x38\x48\x85\xff");
    if(k==5){
        if(!EQ(p,"\x8b\xb6\x6c\x01\0\0")||!EQ(p+43,"\xb2\x04\x48\x8d\x8d\x20\x02\0\0")||
           !EQ(p+62,"\x48\x8d\x8d\x20\x02\0\0\xb2\x04\x44\x8b\xe0\xe8"))return 0;
        q=at(m,(uintptr_t)(p-m.p+79+*(const int*)(p+75)),120);
        return q&&EQ(q,"\x8b\x41\x18\x4c\x8b\xd1")&&EQ(q+15,"\x4c\x8b\x49\x50\x48\x8d\x41\x48\x8b\x49\x58") &&
            EQ(q+64,"\x48\x98\x48\x8d\x0c\x80\x48\xc1\xe1\x04\x44\x38\x1c\x11")&&
            EQ(q+84,"\x8b\x40\x48")&&EQ(q+114,"\x44\x89\x40\x18");
    }
    if(!EQ(p,"\x48\x8b\x8b\x58\x08\0\0\x41\x8b\xd7\xe8")||
       !EQ(p+18,"\x4c\x8d\x70\x38\x48\x8b\x40\x38"))return 0;
    q=at(m,(uintptr_t)(p-m.p+15+*(const int*)(p+11)),140);
    return q&&EQ(q,"\x8b\x81\xb0\x02\0\0")&&EQ(q+60,"\x4d\x8b\x81\xa8\x02\0\0")&&
      EQ(q+82,"\x48\x69\xc8\x08\x01\0\0\x42\x39\x14\x01")&&EQ(q+131,"\x48\x8d\x40\x08");
}
static int compatible(Image m){
    const DWORD hints[]={209258552+3072,232376872+3072,232376928+3072,
      128493972+3072,131614365+3072,128786432+3072,131613235+3072};
    const unsigned char first[]={0,0,0,0x48,0x41,0x8b,0x48};
    const IMAGE_DOS_HEADER *dos=(const IMAGE_DOS_HEADER*)m.p;
    if(!m.p||m.size<4096||dos->e_magic!=IMAGE_DOS_SIGNATURE)return 0;
    const IMAGE_NT_HEADERS64 *pe=(const IMAGE_NT_HEADERS64*)at(m,(uintptr_t)dos->e_lfanew,sizeof(*pe));
    if(!pe||pe->Signature!=IMAGE_NT_SIGNATURE||pe->FileHeader.Machine!=IMAGE_FILE_MACHINE_AMD64||
       pe->OptionalHeader.Magic!=IMAGE_NT_OPTIONAL_HDR64_MAGIC||pe->OptionalHeader.SizeOfImage!=m.size)return 0;
    const IMAGE_SECTION_HEADER *s=IMAGE_FIRST_SECTION(pe);
    if(!at(m,(uintptr_t)((Bytes)s-m.p),sizeof(*s)*pe->FileHeader.NumberOfSections))return 0;
    for(int k=0;k<7;k++){
        int ok=0;
        for(int j=0;j<pe->FileHeader.NumberOfSections&&!ok;j++){
            if((s[j].Characteristics&0xe2000000u)!=(k==0?0x40000000u:k<3?0xc0000000u:0x60000000u))continue;
            size_t len=min(s[j].SizeOfRawData,s[j].Misc.VirtualSize);
            Bytes b=at(m,s[j].VirtualAddress,len);
            if(!b||len<144)return 0;
            size_t r=(size_t)hints[k]-s[j].VirtualAddress;
            if(r<=len-144 && (k<3?layout(m,b+r,k):code_ok(m,b+r,k))){ok=1;break;}
            for(size_t i=0;i<=len-144;i+=k<3?8:1){
                if(k<3?layout(m,b+i,k):(b[i]==first[k]&&code_ok(m,b+i,k))){ok=1;break;}
            }
        }
        if(!ok){
#ifdef OP_TEST_IMAGE
            printf("reject %d\n",k);
#endif
            return 0;
        }
    }
    return 1;
}
#ifndef OP_TEST_IMAGE
static int op_host(void){
    static LONG result;
    LONG cached=InterlockedCompareExchange(&result,0,0);
    if(cached)return cached>0;
    int ok=0;
    __try {
        Bytes base=(Bytes)GetModuleHandleW(NULL);
        if(base){
            const IMAGE_NT_HEADERS64 *pe=(const IMAGE_NT_HEADERS64*)(base+((const IMAGE_DOS_HEADER*)base)->e_lfanew);
            Image m={base,pe->OptionalHeader.SizeOfImage,(uintptr_t)base};
            ok=compatible(m);
        }
    } __except(EXCEPTION_EXECUTE_HANDLER){ok=0;}
    InterlockedExchange(&result,ok?1:-1);
    return ok;
}
#endif
