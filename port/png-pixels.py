# SPDX-License-Identifier: MIT
"""Read RGB/RGBA8 screen captures for checks, without external host packages."""
import pathlib,struct,zlib
def read_png(path):
    data=pathlib.Path(path).read_bytes();assert data[:8]==b'\x89PNG\r\n\x1a\n'
    pos=8;packed=bytearray()
    while pos<len(data):
        size,kind=struct.unpack_from('>I4s',data,pos);chunk=data[pos+8:pos+8+size];pos+=12+size
        if kind==b'IHDR':w,h,bits,color,compression,filtering,interlace=struct.unpack('>IIBBBBB',chunk)
        if kind==b'IDAT':packed.extend(chunk)
    assert bits==8 and color in (2,6) and interlace==0,(bits,color,interlace)
    stride=w*(3 if color==2 else 4);bpp=3 if color==2 else 4
    raw=zlib.decompress(packed);rgb=bytearray();prior=bytearray(stride)
    for y in range(h):
        start=y*(stride+1);f=raw[start];row=bytearray(raw[start+1:start+1+stride])
        for x in range(stride):
            left=row[x-bpp]if x>=bpp else 0;up=prior[x];corner=prior[x-bpp]if x>=bpp else 0
            if f==1:row[x]=(row[x]+left)&255
            elif f==2:row[x]=(row[x]+up)&255
            elif f==3:row[x]=(row[x]+((left+up)//2))&255
            elif f==4:
                p=left+up-corner;dist=[abs(p-left),abs(p-up),abs(p-corner)]
                row[x]=(row[x]+[left,up,corner][dist.index(min(dist))])&255
            else:assert f==0
        if bpp==3:rgb.extend(row)
        else:
            for x in range(0,stride,4):rgb.extend(row[x:x+3])
        prior=row
    return w,h,bytes(rgb)
