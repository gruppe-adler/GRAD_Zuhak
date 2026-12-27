# Satellite map v7

Output: `satmap_v7_lighter.png` (8192 px), next to the other satellite maps in the QGIS export folder.

- Outside the valley: colours of the painted ground surfaces, with a little relief from the original photo.
- Valley: the original photo. Fields, meadows and trees are green, matched to a real photo from the valley. Only fields that are clearly light in the photo stay ploughed. Asphalt stays grey.
- The older maps read the painted surfaces in the wrong order, which gave the hard orange rectangles. The first surface listed for a block is the remainder.

Order: `full.py <folder>` (painted surfaces from the terrain files, uses `foot.py`), `valley.py` (valley outline), `satmap_v7.py <folder> ../satmap_recolored_outside_valley_v4.png`. All of them read and write in one working folder.
