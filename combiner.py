import MapTile
from VMFNode import vectorToString
import os
import random
import argparse


"""
This proof-of-concept random map generator for Left 4 Dead 2 (and other Hammer based maps) loads map tiles from VMF files and puts them together randomly.
"""

TAIL_LENGTH = 3 # The number of portals considered to be the tail of the map. Greater values produce more dead ends.

def chooseConection(connections):
  """Choses a random connection out of the given ones"""
  if len(connections) > 0:
    direction = random.choice(connections)
    portal = random.choice(direction[1])
    otherPortal = random.choice(direction[2])
    connection = (direction[0],portal,otherPortal)
    print("Chose connection %s"%(connection,))
    return connection
  else:
    return None

def collide(box, blockingBoxes):
  """Checks whether two bounding boxes collide"""
  for blockingBox in blockingBoxes:
    if MapTile.collide(blockingBox,box):
      return True
  return False
    
def addTile(base, tile, blockingBoxes):
  """Adds a tile by trying all possible connections"""
  directions = base.findConnections(tile, TAIL_LENGTH)
  for direction in directions:
    for portal in direction[1]:
      for otherPortal in direction[2]:
        connection = (direction[0],portal,otherPortal)
        vectors = base.findPortalsAndVector(tile, connection)
        vector = vectors[0]
        translatedBounds = MapTile.translateBounds(tile.bounds,vector)
        if not collide(translatedBounds,blockingBoxes):
          blockingBoxes.append(translatedBounds)
          base.append(tile, connection, vectors)
          return True
        else:
          print("Tiles collide")
  return False
    
def tryAddTile(base, tile, blockingBoxes):
  """Tries to add a tile by trying one random connection"""
  connections = base.findConnections(tile, TAIL_LENGTH)
  connection = chooseConection(connections)
  if connection is None:
    return False
  vectors = base.findPortalsAndVector(tile, connection)
  vector = vectors[0]
  if vector is None:
    print("Portal size mismatch")
    # TODO: check for portal size match in findConnections
    return False
  translatedBounds = MapTile.translateBounds(tile.bounds,vector)
  if collide(translatedBounds, blockingBoxes):
    print("Tiles collide")
    return False
  else:
    blockingBoxes.append(translatedBounds)
    base.append(tile, connection, vectors)
    return True
    
def selectAndTryToAddTile(base, tiles, blockingBoxes):
  """Selects a random tile and tries to add it to the map"""
  tile = random.choice(tiles)
  print("Chose tile "+os.path.basename(tile.filename))
  success = tryAddTile(base, tile, blockingBoxes)
  if success and tile.getOnce():
    # a tile weighted with an "N_" prefix sits in the pool N+1 times: drop every copy
    tiles[:] = [t for t in tiles if t.family != tile.family]
    print("Removed tile from pool because it specified to be added only once.")
  return success
    
def loadTiles(path, rotate=True):
  """Loads all tiles from a directory. With rotate, every tile also enters the pool turned by 90, 180 and 270 degrees."""
  starts = []
  tiles = []
  finales = []
  listing = os.listdir(path)
  for filename in sorted(listing):
    if filename[-3:] == "vmf":
      basename = os.path.basename(filename)
      print("Loading "+basename)
      maptile = MapTile.MapTile()
      maptile.fromfile(path+filename)
      variants = [maptile] + ([maptile.rotated(k) for k in (1, 2, 3)] if rotate else [])
      if filename[:5] == "start":
        starts.extend(variants)
      elif filename[:6] == "finale":
        finales.extend(variants)
      else:
        if filename[:4] == "once":
          for variant in variants:
            variant.setOnce(True)
        try:
          repeat = int(basename.split('_')[0])
          print("Tile is %d times more likely to be chosen."%(repeat))
        except ValueError:
          repeat = 0
        for variant in variants:
          tiles.extend([variant]*(repeat+1))
  return (starts, tiles, finales)
    
def generate(tilesdir, seed, tilecount, rotate=True):
  """Builds one map. Returns (base, tilesAdded, finaleAdded); base is already closed."""
  random.seed(seed)
  starts, tiles, finales = loadTiles(tilesdir, rotate)
  base = random.choice(starts)
  finale = random.choice(finales)
  blockingBoxes = [base.bounds]

  tilesAdded = 0
  for i in range(tilecount*len(tiles)):
    if not tiles:
      break
    if selectAndTryToAddTile(base, tiles, blockingBoxes):
      tilesAdded += 1
    if tilesAdded == tilecount:
      break
  print("%d tiles added"%(tilesAdded))

  finaleAdded = addTile(base, finale, blockingBoxes)
  if not finaleAdded:
    print("ERROR: Failed to append final \"finale\" tile.")
  base.close()
  return (base, tilesAdded, finaleAdded)

if __name__ == "__main__":
  """Main program"""

  parser = argparse.ArgumentParser()
  parser.add_argument("--tilesdir", help="directory to load the tiles from", default="tiles/office/")
  parser.add_argument("--cfgfile", help="path to store the script for generating the navigation mesh to", default="../../../left4dead2/cfg/combined.cfg")
  parser.add_argument("--outfile", help="path to store the output file to", default="combined.vmf")
  parser.add_argument("--seed", type=int, help="Seed to initialize the pseudo-random number generator with. This random seed affects the selection of tiles and connections. Different values lead to completely different map layouts.", default=42)
  parser.add_argument("--tilecount", type=int, help="How many tiles there should be in the map.", default=19)
  parser.add_argument("--no-rotate", action="store_true", help="Do not use the tiles rotated by 90, 180 and 270 degrees.")
  parser.add_argument("--tries", type=int, default=50, help="How many consecutive seeds (seed, seed+1, ...) to try until a map with a finale is found. A map without a finale is not playable, so it is never written. Use 1 for the old single-shot behaviour.")
  args = parser.parse_args()
  if not args.tilesdir.endswith(("/", os.sep)):
    args.tilesdir += "/"

  base = None
  for attempt in range(max(args.tries, 1)):
    seed = args.seed + attempt
    print("=== Attempt %d, seed %d ==="%(attempt+1, seed))
    candidate, tilesAdded, finaleAdded = generate(args.tilesdir, seed, args.tilecount, not args.no_rotate)
    if finaleAdded and tilesAdded == args.tilecount:
      base = candidate
      print("Seed %d produced a complete map (%d tiles and finale)."%(seed, tilesAdded))
      break
    print("Seed %d discarded (%d/%d tiles, finale %s)."%(seed, tilesAdded, args.tilecount, "placed" if finaleAdded else "missing"))
  if base is None:
    raise SystemExit("No complete map after %d attempt(s); try another --seed, fewer --tilecount or more --tries."%(max(args.tries, 1)))

  with open(args.outfile, "w") as file:
    file.write(base.map.root.ToStringRecurse(0))

  if args.cfgfile:
    try:
      with open(args.cfgfile, "w") as file:
        file.write(base.generateNavMeshScript())
    except IOError:
      fallback = os.path.join(os.path.dirname(os.path.abspath(args.outfile)), os.path.splitext(os.path.basename(args.outfile))[0] + ".cfg")
      try:
        with open(fallback, "w") as file:
          file.write(base.generateNavMeshScript())
        print("Could not write %s, wrote the nav script to %s instead."%(args.cfgfile, fallback))
      except IOError:
        print("Could not write %s."%(args.cfgfile))
