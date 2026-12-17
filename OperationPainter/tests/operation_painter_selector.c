#define SELECTOR_TEST
#include "../native/operation_painter_selector.c"
#include <string.h>
#define CHECK(x) if(!(x))return __LINE__
#define SET(type,p,off,val) (*(type*)((unsigned char*)(p)+(off))=(val))
int main(void){
    uint64_t w[240]={0},r[256]={0},m[100]={0},row[10]={0};
    SET(Bytes,w,0x690,(Bytes)r);
    SET(int,w,0x698,3);SET(int,w,0x69c,4);
    SET(int,r,0x1b8+0x16c,30004001);SET(int,r,0x370+0x16c,30013001);
    CHECK(picker((Bytes)w)==1);
    SET(int,r,0x1b8+0x16c,30999999);CHECK(picker((Bytes)w)==1);
    SET(short,w,0x688,1);CHECK(picker((Bytes)w)==2);
    SET(short,w,0x688,2); CHECK(picker((Bytes)w)==2);
    SET(int,r,0x1b8+0x16c,20004001);CHECK(picker((Bytes)w)==4);
    SET(int,r,0x370+0x16c,20001001);CHECK(picker((Bytes)w)==3);
    SET(short,w,0x688,-1);CHECK(picker((Bytes)w)==4);
    SET(Bytes,m,0x230,(Bytes)row);
    SET(int,m,0x238,1);SET(int,m,0x23c,1);SET(int,m,0x278,1);
    SET(int,row,0,4); CHECK(edit((Bytes)m)==1);
    SET(int,row,0x20,30013001);CHECK(edit((Bytes)m)==2);
    SET(int,row,0x20,20001001);CHECK(edit((Bytes)m)==3);
    SET(int,row,0,2);CHECK(edit((Bytes)m)==4);
    return 0;
}
