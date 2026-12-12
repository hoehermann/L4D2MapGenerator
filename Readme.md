## About:
This is a proof of concept random map generator for Source Based games.  
It is intended to create levels from random map tiles for Left 4 Dead 2.  
Originally abandoned; now maintained as the map generator of the SHADW modding stack (see `shadw-modding`, adapter `l4d2-hammer`).  
Created by Mc$core, ask him for help. Knowledge of Python programming required.  
http://www.hehoe.de/mcs  
CC BY-SA 3.0

**Note:** As of 2019, this generator is not fully operative. The map generation itself is fine, but it looks like the [navigation mesh generation](https://developer.valvesoftware.com/wiki/Navigation_Meshes) was changed. You can see the map, but due to a reportedly troublesome navigation mesh, the the map is "unplayable" in Left 4 Dead 2 as no zombies will spawn.

## Usage:
* Put the files into the directory `…\Steam\SteamApps\common\left 4 dead 2\sdk_content\mapsrc\mcs`.
* Hold shift while performing a right-click in the directory and open a PowerShell or command-line here.
* Run the python script `combiner.py`. The script was tested with Python 3.7.0 and NumPy 1.17.4.
* Open the resulting map source file `combined.vmf` in the Hammer Editor with the appropriate configuration (for L4D2 Hammer is started from the L4D2 Authoring Tools).
* Choose File → Run Map.
* Start L4D2 with the console enabled (using `-console` and `-dev` as command-line parameters is recommended) and load the map (direct execution by Hammer is fine, too).
* Execute the config file `combined.cfg` by entering `exec combined` in the console.
* Press the + key on your keypad repeatedly. This will let the game generate the nav mesh. Keep striking it until the level loads for the second time and cheats are disabled again. Continuing to strike + will do nothing but printing "Finished" to the console.
* Restart L4D2 and start playing!

## Advanced Usage:
* Use `--seed N` and `--tilecount N` for different maps. The generator tries `--tries` consecutive seeds (default 50) until one yields all tiles *and* the finale, and never writes an incomplete map.
* Run `python3 validate_vmf.py combined.vmf --tiles tiles/office/` to check the result (duplicate IDs, spawn point, nav markers) and the tile set.
* In case the final map cannot be added, try a different setting or tweak the map in Hammer.
* Create additional tiles or new tile sets (see below)

## Changes since the original release
- Finale is guaranteed: the old single-shot run lost the finale for 5 of 8 test seeds and wrote a map that could not be finished. Now a seed is retried until the map is complete.
- `info_player_start` is added on the first `info_survivor_position`: the combiner stripped every one from appended tiles and the start tile had none, so the output had no spawn entity.
- `DeleteRecurse` no longer skips the sibling after a deleted node (this was the `TODO: sometimes not all remaining doors are removed`).
- `sides` lists of overlays keep their separating spaces when IDs are shifted (they were glued into one number).
- `once_` tiles are removed from the pool in every weighted copy; `--seed`/`--tilecount` are integers; deprecated `numpy.fromstring` text mode replaced; files use LF.
- `validate_vmf.py` and a GitHub Action generate ten seeds and validate each.

**Verified:** generation, the file checks above and the flood fill (all four new sets, ten seeds each, no leak, finale reachable), on Python 3.13 / NumPy 2.5. **Not verified:** vbsp compile, Hammer load and the in-game nav mesh need a Left 4 Dead 2 install, which was not available. The nav mesh problem noted above is therefore still open.

## Tile rotation and tile sets
- Every tile is also used turned by 90, 180 and 270 degrees (`--no-rotate` turns it off). Rotation moves planes, origins, `angles`, texture axes, displacement vectors, overlay basis vectors and door hinge `axis`; `selftest.py` checks that four turns are the identity and that rotating twice by 90 equals 180.
- Translation now also moves displacement `startposition` and door hinge `axis`, which it previously left behind.
- New procedural sets from `make_tiles.py`: `corridor`, `sewer`, `hospital`, `street` (11 tiles each: start, finale, straights, corner, tee, cross, dead end, pillar hall, rooms). Use `--tilesdir tiles/sewer`. They are plain dev-texture boxes to dress in Hammer; regenerate with `python3 make_tiles.py`.
- `python3 validate_vmf.py map.vmf --reach` flood fills the free space from the start to the finale marker and reports leaks. Exact for the procedural sets; coarse for the office set (sloped brushes), where problems are only warnings.

## Included Features:
- Nonlinear levels
- Support for more than one door per direction
- Support for doors in arbitrary position
- Support for overlays and cubemaps
- Checks for different door sizes
- Loop detection and mending with self
- Support for rectangular shaped map tiles of arbitrary size
- Improved map tile collision detection
- Support for more than one ground level

## Missing Features:
- proper translation of materials
- fully automated nav mesh generation ("pointer" crosshair is not updated with setpos - player interaction needed)
- to be checked: what else apart from overlays and cubemaps needs IDs to operate
- to be checked: alpha blending on displacements
- Improved layout generation
- Calculate distances while generating (Dijkstra?), limit dead-end lengths
- Support ladders
- Improve automatic navigation mesh generation

## Map Tiles:
A map tile is connected to the next tile with a "portal". To define a portal, create a solid brush within the outmost side of the tile. Apply the material `DEV/DEV_BLENDMEASURE` (configurable) to the side facing outward only. This markes this exact position to be a "portal". The combiner looks for portals to mend the tiles together. You may place a `prop_door_rotating` in the vicinity (configurable) of the portal. In case the door leads to nowhere, the combiner will remove the door and leaves the solid in place. In case the door connects to another room, the solid is removed and the door is left in place. A map tile must allow player transit between all portals.  
A tile is always translated only, never rotated. Due to the translation, all positions will become integers (they should be integers anyway). Angles are unaffected.
