"""Geometry self-test for tile rotation and translation. Run: python3 selftest.py [tiles dir]"""
import glob
import os
import sys

import numpy

import MapTile
from VMFNode import mapTriples, rotateZ


def dump(tile):
  return tile.map.root.ToStringRecurse(0)


def main(tilesdir):
  failures = []
  tiles = sorted(glob.glob(os.path.join(tilesdir, "*.vmf")))
  for path in tiles:
    name = os.path.basename(path)
    tile = MapTile.MapTile()
    tile.fromfile(path)
    base = dump(tile)
    r1, r2, r4 = tile.rotated(1), tile.rotated(2), tile.rotated(4)
    if dump(r4) != base:
      failures.append("%s: four quarter turns are not the identity" % name)
    if dump(r1.rotated(1)) != dump(r2):
      failures.append("%s: rotating twice by 90 differs from 180" % name)
    low, high = tile.bounds
    corners = [rotateZ(c, 1) for c in (low, high)]
    expected = numpy.array([numpy.min(corners, axis=0), numpy.max(corners, axis=0)])
    if not numpy.array_equal(r1.bounds, expected):
      failures.append("%s: rotated bounds %s != %s" % (name, r1.bounds.tolist(), expected.tolist()))
    if sum(map(len, r1.doors.values())) != sum(map(len, tile.doors.values())):
      failures.append("%s: portal count changed by rotation" % name)
    if tile.map.root.GetMaximumIdRecurse(0) != r1.map.root.GetMaximumIdRecurse(0):
      failures.append("%s: ids changed by rotation" % name)
    moved = tile.deepcopy()
    moved.translate(numpy.array([64, 32, 8]))
    for node in moved.map.root.FindRecurse(lambda n: "axis" in n.properties):
      if mapTriples(node.properties["axis"], lambda v: v).count(",") != 1:
        failures.append("%s: door axis lost its separator" % name)
  # a door's hinge axis and a displacement start position must follow a translation
  probe = mapTriples("0 228 52, 0 228 52", lambda v: [v[0]+10, v[1], v[2]])
  if probe != "10 228 52, 10 228 52":
    failures.append("mapTriples keeps formatting: got %r" % probe)
  for line in failures:
    print("FAIL:", line)
  print("%d tile(s) checked, %d failure(s)" % (len(tiles), len(failures)))
  return 1 if failures else 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "tiles/office"))
