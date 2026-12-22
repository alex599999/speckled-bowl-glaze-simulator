# Speckled bowl glaze simulator

A 3D model of a real speckled bowl in Unreal Engine 5.9. Pick any of 330 glazes from Mayco, AMACO and BOTZ and see it on the bowl. Made for fun.

![The bowl in every glaze](Pictures/every_glaze_on_the_bowl.png)

## Try it

1. Install Unreal Engine 5.9.
2. Open `MyProject.uproject`.
3. Press Play. Search or filter the library on the left, drag to turn the bowl and scroll to zoom.

## How accurate is it?

Every glaze is an approximation. Colours were measured from the makers' own sample photos. Runniness, thickness and how much clay shows are estimates. Each glaze says how well its look is supported: 76 well supported, 157 fair, 97 rough guesses.

The makers' photos belong to the makers. They are linked here, not copied. The small library pictures are renders of this bowl.

## What is in here

- `Content/BowlSim`: the bowl, glaze material, studio and controls
- `Tools/BowlSim`: the Python scripts that build them. `bowl_model.py` and `glaze_looks.py` run in plain Python; `ue_1` to `ue_7` run in order inside the Unreal editor
- `Glaze library`: the glaze records and links

If you move the project and want to rebuild the bowl shape, change the folder path at the top of `Tools/BowlSim/ue_1_mesh.py`.
