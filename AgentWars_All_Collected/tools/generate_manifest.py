#!/usr/bin/env python3
import json
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[1]
items=[]
for p in (root/"assets").rglob("*"):
 if not p.is_file() or p.name=="asset_manifest.json": continue
 try:
  im=Image.open(p); w,h=im.size; alpha=im.mode=="RGBA" and im.getchannel("A").getextrema()[0]<255
 except Exception: w=h=None; alpha=False
 rel=p.relative_to(root).as_posix(); category=rel.split("/")[1]
 items.append({"asset_id":p.stem,"filename":p.name,"category":category,"path":rel,"width":w,"height":h,"type":p.suffix.lstrip(".").lower(),"transparency":alpha,"description":p.stem.replace("_"," "),"suggested_scale":1.0,"renderer_usage":"Phaser texture"})
(root/"assets/asset_manifest.json").write_text(json.dumps(items,indent=2))
(root/"documentation/ASSET_MANIFEST.md").write_text("# Asset Manifest\\n\\n"+f"Assets discovered: {len(items)}\\n\\n"+"| ID | Category | Path | Size | Alpha |\\n|---|---|---|---|---|\\n"+"\\n".join(f"| {x['asset_id']} | {x['category']} | `{x['path']}` | {x['width']}×{x['height']} | {x['transparency']} |" for x in items))
print("Assets:",len(items))
