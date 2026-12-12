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
  parser.add_argument("--tiles", help="also check every tile in this directory")
  args = parser.parse_args()
  errors, warnings = [], []
  if args.vmf:
    vmf = VMFFile().fromfile(args.vmf)
    e, w = checkVMF(vmf, os.path.basename(args.vmf))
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
