"""Generates the procedural tile sets (corridor, sewer, hospital, street) as Hammer VMF files.

usage: python3 make_tiles.py [output dir, default tiles/]

Each set is a grid of square cells; a tile is a rectangle of cells enclosed by walls, floor and ceiling, with openings
("portals") on its edges. A portal is a thin brush filling the opening whose outward face uses DEV/DEV_BLENDMEASURE; the
combiner removes it where two tiles meet. Everything is plain dev-texture geometry meant to be dressed up in Hammer.
The tiles are checked by validate_vmf.py and selftest.py; whether vbsp compiles them has NOT been tested (no L4D2 here).
"""
import os
import sys

WALL = "DEV/DEV_MEASUREWALL01D"
FLOOR = "DEV/DEV_MEASUREGENERIC01B"
PORTAL = "DEV/DEV_BLENDMEASURE"

SETS = {
  #            cell  opening  height  wall
  "corridor": dict(C=256, W=128, H=128, T=16),
  "sewer":    dict(C=256, W=96,  H=96,  T=16),
  "hospital": dict(C=384, W=192, H=144, T=16),
  "street":   dict(C=512, W=320, H=192, T=16),
}

# shape name -> (cells x, cells y, openings [(side, cell index along that side)], weight prefix, extras)
SHAPES = {
  "start":         (2, 1, [("N", 0)], "", ("start",)),
  "finale":        (2, 2, [("S", 0)], "", ("finale",)),
  "straight":      (1, 1, [("N", 0), ("S", 0)], "2_", ()),
  "corner":        (1, 1, [("N", 0), ("E", 0)], "", ()),
  "tee":           (1, 1, [("N", 0), ("E", 0), ("W", 0)], "", ()),
  "cross":         (1, 1, [("N", 0), ("E", 0), ("S", 0), ("W", 0)], "", ()),
  "deadend":       (1, 1, [("S", 0)], "", ()),
  "pillars":       (1, 1, [("N", 0), ("S", 0)], "", ("pillars",)),
  "hall":          (2, 1, [("W", 0), ("E", 0), ("N", 1)], "", ("pillars",)),
  "room":          (2, 2, [("S", 0), ("N", 1), ("E", 1)], "", ("crates",)),
  "long_straight": (1, 2, [("N", 0), ("S", 0)], "", ()),
}


class Writer:
  def __init__(self):
    self.ids = 0
    self.parts = []
    self.entities = []

  def nid(self):
    self.ids += 1
    return self.ids

  def brush(self, lo, hi, material=WALL, outward=None, face_material=None):
    """Returns the text of one axis aligned box brush. face_material: {face: material} overrides."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    faces = {  # name: (plane points, uaxis, vaxis)
      "S": ((x0, y0, z1), (x1, y0, z1), (x1, y0, z0), "[1 0 0 0]", "[0 0 -1 0]"),
      "T": ((x1, y0, z1), (x0, y0, z1), (x0, y1, z1), "[1 0 0 0]", "[0 1 0 0]"),
      "B": ((x1, y1, z0), (x0, y1, z0), (x0, y0, z0), "[1 0 0 0]", "[0 -1 0 0]"),
      "W": ((x0, y1, z1), (x0, y0, z1), (x0, y0, z0), "[0 -1 0 0]", "[0 0 -1 0]"),
      "N": ((x1, y1, z1), (x0, y1, z1), (x0, y1, z0), "[1 0 0 0]", "[0 0 -1 0]"),
      "E": ((x1, y1, z1), (x1, y1, z0), (x1, y0, z0), "[0 1 0 0]", "[0 0 -1 0]"),
    }
    out = ["\t\tsolid\n\t\t{\n\t\t\t\"id\" \"%d\"\n" % self.nid()]
    for name, (a, b, c, u, v) in faces.items():
      mat = (face_material or {}).get(name, FLOOR if name in "TB" else material)
      plane = "(%d %d %d) (%d %d %d) (%d %d %d)" % (a + b + c)
      out.append("\t\t\tside\n\t\t\t{\n\t\t\t\t\"id\" \"%d\"\n\t\t\t\t\"plane\" \"%s\"\n\t\t\t\t\"material\" \"%s\"\n"
                 "\t\t\t\t\"uaxis\" \"%s 0.25\"\n\t\t\t\t\"vaxis\" \"%s 0.25\"\n\t\t\t\t\"rotation\" \"0\"\n"
                 "\t\t\t\t\"lightmapscale\" \"16\"\n\t\t\t\t\"smoothing_groups\" \"0\"\n\t\t\t}\n" % (self.nid(), plane, mat, u, v))
    out.append("\t\t}\n")
    return "".join(out)

  def world_brush(self, lo, hi, **kw):
    self.parts.append(self.brush(lo, hi, **kw))

  def detail(self, lo, hi):
    """A func_detail brush entity (pillars, crates): does not split vis."""
    body = self.brush(lo, hi).replace("\t\tsolid", "\tsolid").replace("\n\t\t", "\n\t")
    self.entities.append("entity\n{\n\t\"id\" \"%d\"\n\t\"classname\" \"func_detail\"\n%s}\n" % (self.nid(), body))

  def point(self, classname, origin, **props):
    lines = "".join("\t\"%s\" \"%s\"\n" % kv for kv in props.items())
    self.entities.append("entity\n{\n\t\"id\" \"%d\"\n\t\"classname\" \"%s\"\n%s\t\"origin\" \"%d %d %d\"\n}\n" % (self.nid(), classname, lines, origin[0], origin[1], origin[2]))

  def text(self):
    head = ("versioninfo\n{\n\t\"editorversion\" \"400\"\n\t\"editorbuild\" \"5782\"\n\t\"mapversion\" \"1\"\n\t\"formatversion\" \"100\"\n\t\"prefab\" \"0\"\n}\n"
            "visgroups\n{\n}\nviewsettings\n{\n\t\"bSnapToGrid\" \"1\"\n\t\"bShowGrid\" \"1\"\n\t\"nGridSpacing\" \"4\"\n}\n")
    world = ("world\n{\n\t\"id\" \"0\"\n\t\"mapversion\" \"1\"\n\t\"classname\" \"worldspawn\"\n\t\"skyname\" \"sky_day01_01\"\n"
             + "".join(self.parts) + "}\n")
    return head + world + "".join(self.entities)


def segments(length, holes, width, lo):
  """Splits [lo, lo+length] around centred holes of the given width (hole = cell centre list)."""
  cuts = sorted((c - width//2, c + width//2) for c in holes)
  out, pos = [], lo
  for a, b in cuts:
    if a > pos:
      out.append((pos, a))
    pos = b
  if lo + length > pos:
    out.append((pos, lo + length))
  return out


def build_tile(params, shape):
  C, W, H, T = params["C"], params["W"], params["H"], params["T"]
  nx, ny, openings, _prefix, extras = SHAPES[shape]
  Lx, Ly = nx*C, ny*C
  w = Writer()
  w.world_brush((0, 0, -T), (Lx, Ly, 0))            # floor
  w.world_brush((0, 0, H), (Lx, Ly, H + T))         # ceiling
  holes = {s: [] for s in "NESW"}
  for side, idx in openings:
    holes[side].append(idx*C + C//2)
  for a, b in segments(Lx, holes["S"], W, 0):       # south wall, full width
    w.world_brush((a, 0, 0), (b, T, H))
  for a, b in segments(Lx, holes["N"], W, 0):
    w.world_brush((a, Ly - T, 0), (b, Ly, H))
  for a, b in segments(Ly - 2*T, holes["W"], W, T): # west and east walls between the north and south walls
    w.world_brush((0, a, 0), (T, b, H))
  for a, b in segments(Ly - 2*T, holes["E"], W, T):
    w.world_brush((Lx - T, a, 0), (Lx, b, H))
  # cells' lights and decorations
  for i in range(nx):
    for j in range(ny):
      cx, cy = i*C + C//2, j*C + C//2
      w.point("light", (cx, cy, H - 8), _light="255 244 224 200", _lightHDR="-1 -1 -1 1", _lightscaleHDR="1", _distance="0", _fifty_percent_distance="0", _zero_percent_distance="0", style="0")
      if "pillars" in extras:
        q = C//2 - W//2 - 8                          # keep a clear path through the centre
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
          px, py = cx + sx*(W//2 + q//2), cy + sy*(W//2 + q//2)
          w.detail((px - 16, py - 16, 0), (px + 16, py + 16, H))
      if "crates" in extras and (i + j) % 2 == 0:
        w.detail((cx - 48, cy - 48, 0), (cx - 8, cy - 8, 40))
  # portals last, so they hold the highest ids (the combiner's "tail" are the highest ids)
  for side, idx in openings:
    c = idx*C + C//2
    lo_a, hi_a = c - W//2, c + W//2
    box = {"S": ((lo_a, 0, 0), (hi_a, T, H), "S"), "N": ((lo_a, Ly - T, 0), (hi_a, Ly, H), "N"),
           "W": ((0, lo_a, 0), (T, hi_a, H), "W"), "E": ((Lx - T, lo_a, 0), (Lx, hi_a, H), "E")}[side]
    w.world_brush(box[0], box[1], face_material={box[2]: PORTAL})
  if "start" in extras or "finale" in extras:
    tag = "start" if "start" in extras else "finale"
    m = T + 32
    for corner in ((m, m, 4), (Lx - m, Ly - m, 4)):
      w.point("info_null", corner, targetname=tag)
    if tag == "start":
      for k in range(4):
        w.point("info_survivor_position", (Lx//2 - 48 + 32*k, Ly//2, 4), angles="0 90 0", Order=str(k + 1))
      w.point("info_player_start", (Lx//2, Ly//2 + 32, 4), angles="0 90 0")
    else:
      w.point("info_player_start", (Lx//2, Ly//2, 4), angles="0 90 0")
  return w.text()


def main(out):
  count = 0
  for name, params in SETS.items():
    folder = os.path.join(out, name)
    os.makedirs(folder, exist_ok=True)
    for shape in SHAPES:
      prefix = SHAPES[shape][3]
      stem = shape if shape in ("start", "finale") else "%s%s_%s" % (prefix, name, shape)
      if shape in ("start", "finale"):
        stem = shape + "_" + name
      with open(os.path.join(folder, stem + ".vmf"), "w", newline="\n") as handle:
        handle.write(build_tile(params, shape))
      count += 1
  print("wrote %d tiles into %s" % (count, out))


if __name__ == "__main__":
  main(sys.argv[1] if len(sys.argv) > 1 else "tiles")
