"""Sanity checks for a generated (or hand made) VMF before it goes to Hammer/vbsp.

Usage: python3 validate_vmf.py combined.vmf [--tiles tiles/office/]
Exits 1 when a check fails. Everything it checks is something that either makes vbsp refuse the map
or leaves it unplayable in Left 4 Dead 2 (see Readme.md, "What a playable L4D2 map needs").
"""
import argparse
import collections
import glob
import os
import sys
from collections import deque

import numpy

from VMFFile import VMFFile
import MapTile


def classnames(root):
  names = collections.Counter()
  for entity in root.FindRecurse(lambda n: n.name == "entity"):
    names[entity.properties.get("classname", "?")] += 1
  return names


def checkVMF(vmf, label):
  """Returns (errors, warnings) for one parsed VMF."""
  errors, warnings = [], []
  root = vmf.root
  for kind in ("solid", "side", "entity"):
    ids = collections.Counter(n.properties.get("id") for n in root.FindRecurse(lambda n, k=kind: n.name == k))
    dupes = sorted(i for i, c in ids.items() if i is not None and c > 1)
    if dupes:
      errors.append("%s: %d duplicate %s id(s), first %s" % (label, len(dupes), kind, dupes[:5]))
  names = classnames(root)
  if names["info_player_start"] < 1:
    errors.append("%s: no info_player_start (players cannot spawn)" % label)
  leftovers = root.FindRecurse(lambda n: n.name == "side" and n.properties.get("material") == MapTile.OUTSIDE_MATERIAL)
  if leftovers:
    warnings.append("%s: %d side(s) still use %s (open portals)" % (label, len(leftovers), MapTile.OUTSIDE_MATERIAL))
  for need in ("start", "finale"):
    marks = root.FindRecurse(lambda n, w=need: n.name == "entity" and n.properties.get("classname") == "info_null" and n.properties.get("targetname") == w)
    if len(marks) != 2:
      warnings.append("%s: %d info_null '%s' marker(s), the nav script needs exactly 2" % (label, len(marks), need))
  doors = names["prop_door_rotating"]
  if doors:
    warnings.append("%s: %d prop_door_rotating left (check that none opens to the void)" % (label, doors))
  return errors, warnings


VOXEL = 16


def reachability(vmf, label):
  """Voxelises every brush by its bounding box (exact for axis aligned brushes, a coarse hull for slopes) and flood
  fills the free space from the start position.
  Returns (errors, warnings): error when the finale marker is unreachable (in a map made only of axis aligned
  brushes), warning when the flood escapes the map's bounding box (a leak) or the map has curved/sloped brushes."""
  root = vmf.root
  boxes = []
  sloped = 0
  for solid in root.FindRecurse(lambda n: n.name == "solid"):
    points = numpy.array([side.plane for side in solid.children if side.name == "side" and side.plane is not None]).reshape(-1, 3)
    if len(points) == 0:
      continue
    box = numpy.array([points.min(axis=0), points.max(axis=0)])
    flat = all(len(set(p[i] for p in points)) <= 2 for i in range(3)) if len(points) <= 36 else False
    sloped += 0 if flat else 1
    boxes.append(box)
  if not boxes:
    return [], []
  low = numpy.min([b[0] for b in boxes], axis=0) - 2*VOXEL
  high = numpy.max([b[1] for b in boxes], axis=0) + 2*VOXEL
  shape = tuple(int(x) for x in numpy.ceil((high - low)/VOXEL))
  solid = numpy.zeros(shape, dtype=bool)
  for lo, hi in boxes:
    a = numpy.floor((lo - low)/VOXEL).astype(int)
    b = numpy.ceil((hi - low)/VOXEL).astype(int)
    solid[a[0]:b[0], a[1]:b[1], a[2]:b[2]] = True

  def voxel(point):
    return tuple(int(v) for v in numpy.floor((numpy.array(point) - low)/VOXEL))

  def marks(name):
    return root.FindRecurse(lambda n: n.name == "entity" and n.properties.get("classname") == name)
  starts = marks("info_survivor_position") or marks("info_player_start")
  finales = [n for n in marks("info_null") if n.properties.get("targetname") == "finale"]
  if not starts or not finales:
    return [], ["%s: reachability skipped (needs a survivor position and a finale marker)" % label]
  begin = voxel(starts[0].origin + numpy.array([0, 0, 8]))
  if solid[begin]:
    message = "%s: start position is inside solid geometry%s" % (label, " (sloped brushes, bounding boxes are coarse)" if sloped else "")
    return ([], [message]) if sloped else ([message], [])
  seen = numpy.zeros(shape, dtype=bool)
  seen[begin] = True
  queue = deque([begin])
  leak = False
  while queue:
    x, y, z = queue.popleft()
    for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
      n = (x + dx, y + dy, z + dz)
      if not (0 <= n[0] < shape[0] and 0 <= n[1] < shape[1] and 0 <= n[2] < shape[2]):
        continue
      if solid[n] or seen[n]:
        continue
      if min(n) == 0 or any(n[i] == shape[i] - 1 for i in range(3)):
        leak = True
        continue
      seen[n] = True
      queue.append(n)
  errors, warnings = [], []
  reached = [bool(seen[voxel(f.origin + numpy.array([0, 0, 8]))]) for f in finales]
  note = " (map has sloped brushes, bounding-box check only)" if sloped else ""
  if not all(reached):
    (warnings if sloped else errors).append("%s: finale marker not reachable from the start by flood fill%s" % (label, note))
  if leak:
    warnings.append("%s: free space reaches the outside of the map (leak)%s" % (label, note))
  return errors, warnings


def checkTile(path):
  """A tile is usable when its portals exist and sit on the outer faces of its bounds."""
  errors, warnings = [], []
  tile = MapTile.MapTile()
  try:
    tile.fromfile(path)
  except Exception as exc:  # AssertionError from getPortalDirection names the bad plane
    return ["%s: %s" % (path, exc)], []
  count = sum(len(v) for v in tile.doors.values())
  base = os.path.basename(path)
  if count == 0:
    errors.append("%s: no portal (a solid with a %s side)" % (base, MapTile.OUTSIDE_MATERIAL))
  if base.startswith("start") and count < 1:
    errors.append("%s: a start tile needs a portal" % base)
  return errors, warnings


def main():
  parser = argparse.ArgumentParser()
  parser.add_argument("vmf", nargs="?")
  parser.add_argument("--reach", action="store_true", help="flood fill from the start to the finale (slower)")
  parser.add_argument("--tiles", help="also check every tile in this directory")
  args = parser.parse_args()
  errors, warnings = [], []
  if args.vmf:
    vmf = VMFFile().fromfile(args.vmf)
    e, w = checkVMF(vmf, os.path.basename(args.vmf))
    errors += e
    warnings += w
    if args.reach:
      e, w = reachability(vmf, os.path.basename(args.vmf))
      errors += e
      warnings += w
  if args.tiles:
    for path in sorted(glob.glob(os.path.join(args.tiles, "*.vmf"))):
      e, w = checkTile(path)
      errors += e
      warnings += w
  for line in warnings:
    print("WARNING:", line)
  for line in errors:
    print("ERROR:", line)
  print("%d error(s), %d warning(s)" % (len(errors), len(warnings)))
  return 1 if errors else 0


if __name__ == "__main__":
  sys.exit(main())
