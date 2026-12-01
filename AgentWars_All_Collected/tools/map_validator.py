#!/usr/bin/env python3
import json,sys
from collections import deque
def validate(m):
 errors=[]
 w,h=m.get("width"),m.get("height"); t=m.get("terrain")
 if not isinstance(w,int) or not isinstance(h,int): return ["invalid dimensions"]
 if len(t)!=h or any(len(row)!=w for row in t): errors.append("terrain grid dimensions mismatch")
 blocked={(o.get("x"),o.get("y")) for o in m.get("obstacles",[])}
 for team,spawns in m.get("spawns",{}).items():
  for s in spawns:
   x,y=s.get("x"),s.get("y")
   if not (0<=x<w and 0<=y<h): errors.append(f"{team} spawn out of bounds: {s}")
   if (x,y) in blocked: errors.append(f"{team} spawn collides with obstacle: {s}")
 # BFS from first spawn to each spawn, ignoring obstacles
 if t and len(t)==h and all(len(row)==w for row in t):
  starts=[s for a in m.get("spawns",{}).values() for s in a]
  if starts:
   start=starts[0]; seen=set(); q=deque([(start["x"],start["y"])]); seen.add((start["x"],start["y"]))
   while q:
    x,y=q.popleft()
    for nx,ny in [(x+1,y),(x-1,y),(x,y+1),(x,y-1)]:
     if 0<=nx<w and 0<=ny<h and (nx,ny) not in blocked and (nx,ny) not in seen:
      seen.add((nx,ny)); q.append((nx,ny))
   for s in starts:
    if (s["x"],s["y"]) not in seen: errors.append(f"spawn unreachable from first spawn: {s}")
 return errors
if __name__=="__main__":
 m=json.load(open(sys.argv[1])); e=validate(m); print("PASS" if not e else "FAIL"); [print(x) for x in e]; sys.exit(bool(e))
