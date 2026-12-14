"""CityHash64 for the ASCII and UTF-16LE UE package identifiers used by SNII."""
import struct
MASK=(1<<64)-1
K1=0xb492b66fbe98f273
K2=0x9ae16a3b2f90404f
def rot(x,b):
    x &= MASK
    return (x>>b | x<<(64-b)) & MASK
def mix(x):
    x &= MASK
    return x ^ (x>>47)
def pair(x,y,m=0x9ddfea08eb382d69):
    a=mix((x^y)*m)
    return mix((y^a)*m)*m&MASK
def swap(x):return int.from_bytes((x&MASK).to_bytes(8,'little'),'big')
def city(s):
    n=len(s)
    def q(i):return struct.unpack_from('<Q',s,i)[0]
    def d(i):return struct.unpack_from('<I',s,i)[0]
    m=K2+n*2
    if n<=16:
        if n>=8:
            a=q(0)+K2;b=q(n-8)
            return pair(rot(b,37)*m+a,(rot(a,25)+b)*m,m)
        if n>=4:return pair(n+(d(0)<<3),d(n-4),m)
        if n==0:return K2
        return mix((s[0]+(s[n>>1]<<8))*K2^(n+(s[n-1]<<2))*0xc3a5c85c97cb3127)*K2&MASK
    if n<=32:
        a=q(0)*K1;b=q(8);c=q(n-8)*m;e=q(n-16)*K2
        return pair(rot(a+b,43)+rot(c,30)+e,a+rot(b+K2,18)+c,m)
    if n<=64:
        a=q(0)*K2;b=q(8);c=q(n-24);e=q(n-32)
        f=q(16)*K2;g=q(24)*9;h=q(n-8);i=q(n-16)*m
        u=rot(a+h,43)+(rot(b,30)+c)*9
        v=((a+h)^e)+g+1
        w=swap((u+v)*m)+i
        x=rot(f+g,42)+c
        y=(swap((v+w)*m)+h)*m
        z=f+g+c
        a=swap((x+z)*m+y)+b
        return (mix((z+a)*m+e+i)*m+x)&MASK
    def weak(j,a,b):
        w,x,y,z=struct.unpack_from('<4Q',s,j)
        a+=w
        b=rot(b+a+z,21)
        return (a+x+y+z)&MASK,(b+a+rot(a+x+y,44))&MASK
    x=q(n-40);y=q(n-16)+q(n-56);z=pair(q(n-48)+n,q(n-24))
    v,t=weak(n-64,n,z);w,u=weak(n-32,y+K1,x);x=x*K1+q(0)
    for j in range(0,(n-1)//64*64,64):
        x=rot(x+y+v+q(j+8),37)*K1^u
        y=rot(y+t+q(j+48),42)*K1+v+q(j+40)
        z=rot(z+w,33)*K1
        v,t=weak(j,t*K1,x+w)
        w,u=weak(j+32,z+u,y+q(j+16))
        x,z=z,x
    return pair(pair(v,w)+mix(y)*K1+z,pair(t,u)+x)
def ue_id(s):return city(s.lower().encode('utf-16le'))
def name_hash(s):return city(s.lower().encode('ascii'))
