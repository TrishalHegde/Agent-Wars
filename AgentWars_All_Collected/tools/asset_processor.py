#!/usr/bin/env python3
from PIL import Image
from pathlib import Path
import json, argparse
def process(src, dst, max_size=512, remove_white=False):
    im=Image.open(src).convert("RGBA")
    if remove_white:
        px=im.load()
        for y in range(im.height):
            for x in range(im.width):
                r,g,b,a=px[x,y]
                if min(r,g,b)>235: px[x,y]=(r,g,b,0)
    bbox=im.getbbox()
    if bbox: im=im.crop(bbox)
    im.thumbnail((max_size,max_size))
    Path(dst).parent.mkdir(parents=True,exist_ok=True)
    im.save(dst)
    return {"width":im.width,"height":im.height}
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("src"); p.add_argument("dst"); p.add_argument("--max-size",type=int,default=512); p.add_argument("--remove-white",action="store_true")
    a=p.parse_args(); print(process(a.src,a.dst,a.max_size,a.remove_white))
