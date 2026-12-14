import struct
M = 2**64-1
K = 0xb492b66fbe98f273

def rotate(x,n):
    x &= M
    return ((x >> n) | (x << (64-n))) & M

def combine(x,y):
    k = 0x9ddfea08eb382d69
    x = ((x^y)*k)&M
    y = ((x^(x>>47)^y)*k)&M
    return (y^(y>>47))*k&M

def package_id(name):
    # CityHash64 long-input branch. Only long UE package paths are tested.
    data=name.lower().encode('utf-16le')
    n=len(data)
    assert n>64
    def q(i): return struct.unpack_from('<Q',data,i)[0]
    def pair(i,a,b):
        h,j,k,l=struct.unpack_from('<4Q',data,i)
        a+=h
        b=rotate(b+a+l,21)
        return (a+j+k+l)&M,(a+b+rotate(a+j+k,44))&M
    x=q(n-40)
    y=q(n-16)+q(n-56)
    z=combine(q(n-48)+n,q(n-24))
    v,t=pair(n-64,n,z)
    w,u=pair(n-32,y+K,x)
    x=x*K+q(0)
    for i in range(0,(n-1)//64*64,64):
        x=rotate(x+y+v+q(i+8),37)*K^u
        y=rotate(y+t+q(i+48),42)*K+v+q(i+40)
        z=rotate(z+w,33)*K
        v,t=pair(i,t*K,x+w)
        w,u=pair(i+32,z+u,y+q(i+16))
        x,z=z,x
    a=combine(v,w)+((y&M)^((y&M)>>47))*K+z
    return combine(a,combine(t,u)+x)

def zen(data):
    header=struct.unpack_from('<13I',data)
    count,size=struct.unpack_from('<II',data,52)
    j=68+8*count
    p=j+2*count
    names=[]
    for i in range(j,p,2):
        code=int.from_bytes(data[i:i+2],'big')
        length=(code&32767)*(1+(code>>15))
        names.append(data[p:p+length].decode('utf-16le' if code>>15 else 'utf8'))
        p+=length
    assert p==68+10*count+size
    return header,names

class Package:
    def __init__(self, path):
        self.d = d = path if isinstance(path, bytes) else path.read_bytes()
        self.h, self.names = h, names = zen(d)
        self.path = names[h[2]]
        self.body = d[h[1]:]
        # UE5.4 imported package name batch. Reuse stage one's batch reader.
        self.deps = zen(d[h[12]-52:])[1] if h[12] < h[1] else []
        self.exports = []
        for pos in range(h[8], h[9], 72):
            start, length, idx = struct.unpack_from("<QQI", d, pos)
            blob = self.body[start:start+length]
            assert len(blob) == length
            self.exports.append((names[idx], blob))

    def fname(self, b, pos):
        idx, number = struct.unpack_from("<II", b, pos)
        return self.names[idx] + (f"_{number-1}" if number else "")

    def resolve(self, ref):
        assert 0 < -ref <= (self.h[8]-self.h[7])//8
        a, = struct.unpack_from("<Q", self.d, self.h[7]+8*(-ref-1))
        assert a >> 62 == 2
        idx = a & 0xffffffff
        assert idx < (self.h[7]-self.h[6])//8
        value, = struct.unpack_from("<Q", self.d, self.h[6]+8*idx)
        return self.deps[(a >> 32) & 0x3fffffff], f"{value:016x}"
