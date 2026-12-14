/* Only the transient configured aircraft narrative MIC names, AC8 26581806 Win64.
 * No engine calls. No allocation, retained pointers, FString or TSoftObjectPtr copies.
 * The reflected Find result must agree with the live map, key, ID and current names.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stddef.h>

typedef const unsigned char *Bytes;
typedef struct { uint32_t index,number; } Name;
typedef struct { Name package,asset; } Names;
typedef struct {
    unsigned char base[8];
    int32_t skin;
    unsigned char before_ref[0x30-12];
    int32_t weak_index,weak_serial;
    Names names;
    const void *sub;
    int32_t sub_num,sub_cap;
    unsigned char rest[0xf8-0x58];
} SkinRow;
typedef struct { int32_t key,pad; SkinRow value; int32_t next,bucket; } SkinEntry;
typedef struct { SkinEntry *data; int32_t num,cap; } Entries;
_Static_assert(sizeof(SkinEntry)==0x108 && offsetof(SkinEntry,value)==8,"entry layout");
_Static_assert(offsetof(SkinRow,names)==0x38 && offsetof(SkinRow,sub)==0x48 &&
               offsetof(SkinRow,rest)==0x58,"row layout");
enum { STOCK=1,SECOND=2,FOREIGN=3,REJECT=4,HOST=5,BUSY_CACHE=6,FAULT=7 };
static int aligned_ptr(const void *address) {
    uintptr_t p=(uintptr_t)address;
    return p>=0x10000 && p<0x00007ffffffe0000ULL && !(p&7);
}
#include "operation_painter_model.h"
static int admitted(int id){ return OP_STORY_IDS(id); }
static int same_names(Names a,Names b) {
    return a.package.index==b.package.index && a.asset.index==b.asset.index &&
           a.package.number==b.package.number && a.asset.number==b.asset.number;
}
static int state(const SkinRow *r,Names original,Names second){
    if(same_names(r->names,original))return STOCK;
    if(same_names(r->names,second))return SECOND;
    return FOREIGN;
}
static int visit(Bytes manager, const SkinRow *observed, int id, Names original, Names second, int op){
    if(!admitted(id)||!aligned_ptr(manager)||!aligned_ptr(observed)||op<0||op>2)return REJECT;
    if(!original.package.index||!original.asset.index||!second.package.index||!second.asset.index||
       original.package.index==second.package.index||original.asset.index==second.asset.index||
       original.asset.number||original.package.number||second.asset.number||second.package.number)return REJECT;
    const Entries *entries=(const Entries*)(manager+0x2a8);
    if(!aligned_ptr(entries->data)||entries->num<=0||entries->num>entries->cap||entries->cap>1048576)return REJECT;
    uintptr_t offset=(uintptr_t)observed-(uintptr_t)entries->data;
    if(offset%sizeof(SkinEntry)!=offsetof(SkinEntry,value)||offset/sizeof(SkinEntry)>=(uintptr_t)entries->num)return REJECT;
    SkinEntry *item=&entries->data[offset/sizeof(SkinEntry)];
    SkinRow *row=&item->value;
    if(row!=observed||item->key!=id||row->skin!=id)return REJECT;
    if(row->sub_num||row->sub_cap<0||row->sub_cap>1024)return REJECT;
    int current=state(row,original,second);
    if(!op||current==FOREIGN||current==op)return current;
    /* Do not transplant resolved object caches, subpaths or flags. */
    if(row->weak_serial!=0||(row->weak_index!=0&&row->weak_index!=-1))return BUSY_CACHE;
    row->names=(op==SECOND)?second:original;
    return state(row,original,second);
}

#ifndef PATHS_FIXTURE
static int supported(void){
    Bytes exe=(Bytes)GetModuleHandleW(NULL);
    if(!exe||((const IMAGE_DOS_HEADER*)exe)->e_magic!=IMAGE_DOS_SIGNATURE)return 0;
    const IMAGE_NT_HEADERS64 *pe=(const IMAGE_NT_HEADERS64*)(exe+((const IMAGE_DOS_HEADER*)exe)->e_lfanew);
    return pe->Signature==IMAGE_NT_SIGNATURE && pe->FileHeader.Machine==IMAGE_FILE_MACHINE_AMD64 &&
           pe->FileHeader.TimeDateStamp==0x6af3d2ba && pe->OptionalHeader.SizeOfImage==0x215f4000;
}
#endif
/* Same Lua 5.4 ABI as the existing selector. Return one of the caller's
 * trailing small integer constants. No Lua stack modifications. */
typedef struct { int64_t value; uint8_t tag,padding[7]; } Argument;
_Static_assert(sizeof(Argument)==16,"Lua TValue layout");
__declspec(dllexport) int operation_painter_path(Bytes L) {
    __try {
        if(!aligned_ptr(L))return 0;
        const Argument *top=*(const Argument*const*)(L+16);
        Bytes ci=*(Bytes const*)(L+32);
        if(!aligned_ptr(top)||!aligned_ptr(ci)||*(const Argument*const*)ci!=top-17)return 0;
        const Argument *args=top-16;
        for(int i=0;i<16;i++)if(args[i].tag!=3)return 0;
        if(args[8].value!=0x534e5032)return 0;
        for(int j=1;j<=7;j++)if(top[-j].value!=j)return 0;
#ifndef PATHS_FIXTURE
        if(!supported())return HOST;
#endif
        for(int k=2;k<8;k++)if(args[k].value<0||args[k].value>UINT32_MAX)return REJECT;
        if(args[2].value>INT32_MAX||args[7].value>2)return REJECT;
        Names stock={{(uint32_t)args[3].value,0},{(uint32_t)args[4].value,0}};
        Names variant={{(uint32_t)args[5].value,0},{(uint32_t)args[6].value,0}};
        return visit((Bytes)args[0].value,(const SkinRow*)args[1].value,(int)args[2].value,
                     stock,variant,(int)args[7].value);
    } __except(EXCEPTION_EXECUTE_HANDLER) {return FAULT;}
}
