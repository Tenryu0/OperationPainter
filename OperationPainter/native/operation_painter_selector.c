/* AC8 26581806 x64: two read-only, fixed-layout menu queries.
 * No detours, game function calls, allocation, external process or file access.
 * No Lua imports. Lua 5.4 returns the last N arguments; the first return is
 * the answer. The other returned sentinels are discarded by the caller.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
typedef const unsigned char *Bytes;
#define AT(type,p,off) (*(const type *)((Bytes)(p)+(off)))
static int sane(Bytes p) {
    uintptr_t x=(uintptr_t)p;
    return x>=0x10000 && x<0x00007fffffe00000ULL && !(x&7);
}
#include "operation_painter_model.h"
static int plane_skin(int n) { return OP_MENU_IDS(n); }
/* 1 configured aircraft native Narrative, 2 configured aircraft ordinary, 3 foreign,
 * 4 pending/ambiguous. A zero by itself does not identify an aircraft. */
static int picker(Bytes w) {
    const int index=AT(short,w,0x688);
    const int n=AT(int,w,0x698),cap=AT(int,w,0x69c);
    Bytes rows=AT(Bytes,w,0x690);
    int own=0,other=0,zero=0,id=-1;
    if(!sane(rows)||n<1||n>512||cap<n||cap>4096||index<0||index>=n) return 4;
    for(int i=0;i<n;i++) {
        int k=AT(int,rows,0x1b8*i+0x16c);
        if(i==index) id=k;
        if(k==0) ++zero;
        else if(plane_skin(k)) ++own;
        else if(k>0) ++other;
    }
    if(!own && other) return 3;
    if(!own || other || zero>1 || id<0) return 4;
    return id==0 ? 1 : 2;
}
/* LiveUILocalDataManager edit model, key 4. This is only an extra veto.
 * Follow the native hash chain to avoid reading deleted TMap slots. */
static int edit(Bytes manager) {
    Bytes map=manager+0x220;
    int n=AT(int,map,0x18),cap=AT(int,map,0x1c),h=AT(int,map,0x58);
    Bytes entries=AT(Bytes,map,0x10),buckets=AT(Bytes,map,0x50);
    if(n<=0||n>128||cap<n||cap>1024||h<=0||h>1024||(h&(h-1))||!sane(entries)) return 4;
    if(!buckets && h<=1) buckets=map+0x48;
    if(!sane(buckets)) return 4;
    int j=AT(int,buckets,4*(4&(h-1)));
    for(int i=0;i<n && j>=0 && j<n;i++){
        Bytes pair=entries+0x50*j;
        if(pair[0]==4){
            int skin=AT(int,pair,0x20);
            return skin==0 ? 1 : plane_skin(skin) ? 2 : skin>0 ? 3 : 4;
        }
        j=AT(int,pair,0x48);
    }
    return 4;
}
#ifndef SELECTOR_TEST
static int host(void) {
    Bytes image=(Bytes)GetModuleHandleW(NULL);
    if(!image || AT(WORD,image,0)!=0x5a4d) return 0;
    Bytes pe=image+AT(DWORD,image,0x3c);
    return AT(DWORD,pe,0)==0x4550 && AT(WORD,pe,4)==0x8664 &&
        AT(DWORD,pe,8)==0x6af3d2ba && AT(DWORD,pe,24+56)==0x215f4000;
}
#endif
/* Only accept the exact Lua 5.4 x64 call shape used by menu.lua.
 * Count 5 returns -1 for a different host. Count 0 fails closed. */
static int query(Bytes L,int model) {
    __try {
        if(!sane(L)) return 0;
        Bytes top=AT(Bytes,L,16),ci=AT(Bytes,L,32);
        if(!sane(top)||!sane(ci)||AT(Bytes,ci,0)!=top-8*16) return 0;
        Bytes a=top-7*16;
        for(int i=0;i<7;i++) if(a[i*16+8]!=3) return 0;
        if(AT(int64_t,a,16)!=0x534e4949 || AT(int64_t,a,32)!=-1) return 0;
        for(int i=0;i<4;i++) if(AT(int64_t,a,48+i*16)!=4-i) return 0;
#ifndef SELECTOR_TEST
        if(!host()) return 5;
#endif
        Bytes object=AT(Bytes,a,0);
        if(!sane(object)) return 0;
        return model ? edit(object) : picker(object);
    } __except(EXCEPTION_EXECUTE_HANDLER) {return 0;}
}
__declspec(dllexport) int painter_focus(Bytes L){return query(L,0);}
__declspec(dllexport) int painter_edit(Bytes L){return query(L,1);}
