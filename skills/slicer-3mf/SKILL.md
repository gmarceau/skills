---
name: slicer-3mf
description: How to do 3D-printing tasks — design a part as parametric source (build123d, or a Claude 3D Builds artifact), stress test it in 3D Builds, check it as STEP in Shapr3D, and ship it as a print-ready slicer project (Creality Print, OrcaSlicer, Bambu Studio) with lib3mf-slicer-settings. Use when modelling a printable object, stress testing a print, using 3D Builds, generating STL/STEP/3MF files, or editing slicer project files.
---

# 3D-printing tasks

Reference project: `~/code/3d-printing/water-bottle-spigot-cap` — copy its
layout and conventions for a new model.

## Two tools, one pipeline

- **Claude 3D Builds** (a claude.ai artifact template, beta) designs and
  checks the shape: a parametric model the user can turn and edit in the
  browser, stress tests that know about walls, infill and creep, and simulated
  physics.
- **lib3mf-slicer-settings** makes the file to print. The 3MF that 3D Builds
  exports has walls, infill and layer height, but no printer or filament
  profile, so it is not the file to hand over.

Keep one source for each design, and say which it is:

- **build123d** (the default for a project with a repo, tests and a Taskfile).
  3D Builds then only checks the exported STEP.
- **3D Builds** (for a quick part, or when the user wants to shape it in the
  browser). Its source is Partdown, a parametric text format. Save the
  `.part.txt` files in the repo too. The user can edit the design in the
  browser, so read it again before each change.

## Pipeline

1. **Model** — in 3D Builds (see below), or in Python: a `uv` project (see the
   `python-stack` skill), CAD solids with **build123d**. Every dimension lives
   in one params module, so the design stays parametric. If CAD is not
   appropriate, use OpenSCAD -> STL -> 3MF
2. **Stress test** in 3D Builds any part that carries a load.
3. **Review as STEP in Shapr3D** — export the solids with `export_step`
   (one named body per part) and let the user check them in Shapr3D before
   printing anything.
4. **Ship as a slicer project** — put the mesh (of the solids, or from
   the 3D Builds 3MF) into a `.3mf` project with **lib3mf-slicer-settings**
   (<https://github.com/gmarceau/lib3mf-slicer-settings>, checked out in
   `~/code/`). The printer is a Creality K2, and the slicer is Creality Print.
5. **Drive it with a Taskfile** — one task per printable file, plus `step`,
   `reset` and `check` (pytest + `mypy --strict`).

## 3D Builds from Claude Code

Use the `claude-artifacts` MCP tools (some are deferred: find them with
ToolSearch). `describe_type` on the "3D Builds" type gives the instructions,
and its command's `--help TOPIC` gives the rest: follow those. The command runs
locally. It imports STEP, STL and 3MF, exports all three to disk, and runs the
stress tests and physics.

What they don't say:

- Ask the user before creating an artifact: it stays on their account and uses
  plan limits.
- To test a build123d part, `--import` its STEP as it is. `--redraw` is only for
  moving the source to Partdown.
- The K2 is not in the printer list. Save it in `project/printer.txt`:
  `{"name": "Creality K2", "bed": ["260 mm", "260 mm", "260 mm"]}`
- Test with the material, walls, infill and bed side that the slicer project
  will use.
- Playwright cannot sign in to claude.ai (bot check). Ask the user to look at
  the artifact page in their own browser.

### From 3D Builds to the K2 project

`read_mesh` reads the 3D Builds 3MF directly. Start from a copy of a saved K2
project that holds one object:

```python
swap_mesh(project, read_mesh("hook.3mf"))     # keeps the K2 profile and filament
apply_print_settings(project, {"wall_loops": 4, "sparse_infill_density": "40%"})
assert not check_project(project) and not private_paths(project)
```

Pass the walls and infill that the stress test used: `swap_mesh` keeps the old
project's settings, not those of the 3D Builds file. For several objects, use
`read_meshes` and `swap_meshes`. The part lies as it does in the 3D Builds 3MF,
so set `print_bed` there.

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

- Check that the slicer project's material, walls and infill still match the
  stress test. If the user changed them in the slicer, run the test again.
- Run `task check`: the tests should check the geometry too (watertight
  mesh, size, fit), not only the code.
- Tell the user which files to open in Shapr3D and which to open in the
  slicer, and give the link of the 3D Builds artifact if there is one.
