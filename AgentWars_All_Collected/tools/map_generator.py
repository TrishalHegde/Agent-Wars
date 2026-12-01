#!/usr/bin/env python3
import random,json,argparse
from pathlib import Path
def generate(name,seed=1,width=40,height=40):
    r=random.Random(seed); grid=[[r.choice(["open","metal","concrete"]) for x in range(width)] for y in range(height)]
    for y in range(height):
      for x in range(width):
        if x in (width//2-1,width//2) or y in (height//2-1,height//2): grid[y][x]="open"
    obstacles=[]
    for _ in range(int(width*height*.07)):
      x=r.randrange(3,width-3); y=r.randrange(3,height-3)
      if abs(x-width//2)<5 and abs(y-height//2)<5: continue
      obstacles.append({"x":x,"y":y,"type":r.choice(["wall","crate","rubble","cover"])})
    return {"id":name,"seed":seed,"width":width,"height":height,"terrain":grid,"obstacles":obstacles,
      "structures":[{"x":8,"y":8,"type":"bunker"},{"x":width-9,"y":height-9,"type":"ruin"}],
      "spawns":{"team_a":[{"x":3,"y":3},{"x":3,"y":5}],"team_b":[{"x":width-4,"y":height-4},{"x":width-4,"y":height-6}]}}
if __name__=="__main__":
 p=argparse.ArgumentParser(); p.add_argument("--name",default="custom_map"); p.add_argument("--seed",type=int,default=1); p.add_argument("--out",default="map.json"); a=p.parse_args()
 Path(a.out).write_text(json.dumps(generate(a.name,a.seed),indent=2)); print(a.out)
