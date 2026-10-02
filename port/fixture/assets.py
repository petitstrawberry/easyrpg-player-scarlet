#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate original geometric PNG assets; no game or RTP assets are imported."""
import pathlib,struct,sys,zlib
out=pathlib.Path(sys.argv[1])
def png(relative,w,h,pixel):
    def chunk(kind,body): return struct.pack('>I',len(body))+kind+body+struct.pack('>I',zlib.crc32(kind+body))
    palette=[(0,0,0,0)];indices={(0,0,0,0):0};rows=bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            rgba=pixel(x,y)
            if rgba not in indices:indices[rgba]=len(palette);palette.append(rgba)
            rows.append(indices[rgba])
    assert len(palette)<=256
    data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,3,0,0,0))
    data+=chunk(b'PLTE',bytes(c for rgba in palette for c in rgba[:3]))+chunk(b'tRNS',bytes(rgba[3]for rgba in palette))
    data+=chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b'')
    p=out/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
def tile(x,y):
    if x>=288:return (0,0,0,0) # transparent first upper tile at (288,0)
    return (24,64,104,255) if x%16==0 or y%16==0 else (36,92,128,255)
def hero(x,y):
    px,py=x%24,y%32
    return (255,230,80,255) if 7<=px<=16 and 9<=py<=28 else (0,0,0,0)
def title(x,y):
    if 32<x<288 and 32<y<112: return (40,110,145,255)
    return (12,28,52,255)
png('ChipSet/Tiles.png',480,256,tile)
png('CharSet/Hero.png',288,256,hero)
png('Title/Title.png',320,240,title)
# Original menu skin, including visible text colours. Save UI requires a skin.
def system(x,y):
    if x==0 and y==0:return (0,0,0,0)
    if y>=48:return (236,240,248,255)
    if x<32:return (20,32,60,255)
    return (64,112,168,255) if x%8 in (0,7) or y%8 in (0,7) else (32,52,90,255)
png('System/FixtureSystem.png',160,80,system)
(out/'RPG_RT.ini').write_text('[RPG_RT]\nGameTitle=Scarlet native fixture\nFullPackageFlag=1\n')
(out/'EasyRPG.ini').write_text('[EasyRPG]\nEncoding=windows-1252\n')
