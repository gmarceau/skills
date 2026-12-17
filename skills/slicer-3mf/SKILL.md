---
name: slicer-3mf
description: How to do 3D-printing tasks — design a part as parametric Python (build123d), check it as STEP in Shapr3D, and ship it as a print-ready slicer project (Creality Print, OrcaSlicer, Bambu Studio) with lib3mf-slicer-settings. Use when modelling a printable object, generating STL/STEP/3MF files, or editing slicer project files.
---

# 3D-printing tasks

Reference project: `~/code/3d-printing/water-bottle-spigot-cap` — copy its
layout and conventions for a new model.

## Pipeline

1. **Model in Python** — a `uv` project (see the `python-stack` skill), CAD
   solids with **build123d**. Every dimension lives in one params module, so the
   design stays parametric. If CAD is not appropriate, use OpenSCAD -> STL ->
   3MF
2. **Review as STEP in Shapr3D** — export the solids with `export_step`
   (one named body per part) and let the user check them in Shapr3D before
   printing anything.
3. **Ship as a slicer project** — mesh the solids and put the mesh into a
   `.3mf` project with **lib3mf-slicer-settings**
   (<https://github.com/gmarceau/lib3mf-slicer-settings>, checked out in
   `~/code/`). The printer is a Creality K2, and the slicer is Creality Print.
4. **Drive it with a Taskfile** — one task per printable file, plus `step`,
   `reset` and `check` (pytest + `mypy --strict`).

## lib3mf-slicer-settings, briefly

Ordinary 3MF libraries throw away the slicer's settings, plates and
thumbnails when they save. This library edits the project in place instead:

- `swap_mesh(project, mesh)` replaces the model and keeps the print
  settings, so a rebuild keeps whatever the user picked in the slicer.
- `apply_print_settings(project, {...})` sets print settings by the
  slicer's own key names (`wall_loops`, `layer_height`, …).
- `scrub_paths` and `private_paths` remove the absolute file paths that the
  slicer records. Run them before sharing a file.

## Design for printing

- Supports are fine when the shape needs them; minimize them when it is
  practical (overhangs at 45° or less, chamfers instead of flat ceilings, a
  large flat face on the bed, a better print orientation or a split). When
  unsure whether a part should use supports, ask the user.
- Print a small test piece first for any fit (threads, snaps, press fits),
  and keep the clearances as parameters.
- Split parts that are too large or that have bad print orientations, and
  join them with pegs or other joints.

## Before handing off

- Run `task check`: the tests should check the geometry too (watertight
  mesh, size, fit), not only the code.
- Tell the user which files to open in Shapr3D and which to open in the
  slicer.
