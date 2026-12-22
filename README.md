# Speckled bowl glaze simulator

A 3D model of a real speckled bowl in Unreal Engine 5.9. Pick any of 330 glazes from Mayco, AMACO and BOTZ and see it on the bowl. Made for fun.

![The bowl in every glaze](Pictures/every_glaze_on_the_bowl.png)

## Try it

1. Install Unreal Engine 5.9.
2. Open `MyProject.uproject`. The first time takes a few minutes while Unreal prepares the materials.
3. Press Play. Search or filter the library on the left, drag to turn the bowl and scroll to zoom.
4. For the most realistic picture, press **Photo quality** and keep still. The normal picture stays while the photo is made, then the photo fades in after a few seconds and keeps improving for up to half a minute, depending on the size of the window. It switches back to the normal picture as soon as you turn the bowl.

It needs a graphics card with hardware ray tracing (on a Mac, an M3 or newer).

## How it works

- **Glaze is glass over clay.** Light goes in, is coloured on the way through, bounces off the clay and comes out again. Thin glaze shows the clay; thick glaze hides it. This is worked out beforehand and stored in a small table, so it runs live.
- **Glaze runs.** A small flow simulation decides where it thins over the rim and pools at the bottom, for six levels of runniness.
- **The clay toasts golden** where the glaze is thin, as on the real bowl.
- **Surfaces are calculated, not photographed.** Grain, iron specks, crystals, runs, crackle and beads are all made by the programs in `Tools/BowlSim/surface`.
- **Daylight.** A window-lit room, a real camera lens, and a picture curve that keeps colours true.

## How accurate is it?

Every glaze is an approximation. Colours were matched to the makers' own sample photos, then all 330 were compared side by side with those photos and corrected by eye. Runniness, thickness, shine and how much clay shows are estimates. Each glaze says how well its look is supported: 76 well supported, 162 fair, 92 rough guesses.

The makers' photos belong to the makers. They are linked here, not copied. The small library pictures are renders of this bowl.

## What is in here

- `Content/BowlSim`: the bowl, materials, studio and controls
- `Tools/BowlSim`: the scripts that build them (order below)
- `Glaze library`: the glaze records and links

### Building it again

1. `Tools/BowlSim/surface/make.sh` makes the surface pictures (Mac, about a minute, needs Xcode's command line tools). They are large, so they are not kept in Git.
2. `glaze_looks.py` works out all 330 glazes in plain Python (a few seconds). Notes made by eye are in `glazes/style_notes.py`.
3. Inside the Unreal editor, run `ue_0` to `ue_7` in order, then `ue_6` once more.

To change one glaze: edit its line in `glazes/style_notes.py`, run `glaze_looks.py`, then run `ue_6_logic.py` in Unreal.
