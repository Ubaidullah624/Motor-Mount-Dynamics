# Reproduction guide

## Prerequisites and assumptions

- Original environment: ANSYS Workbench / Mechanical Student 2027 R1, built-in IronPython scripting editor. These are Mechanical automation scripts, not standalone CPython solvers.
- Import the supplied STEP as one solid per model into a fresh Modal system. Use separate projects for the two designs. Confirm millimetres and Structural Steel (E = 200 GPa, ν = 0.30, density = 7850 kg/m³).
- Four wall bores and four motor bores; fixed rear face, equivalent motor mass 12 kg at (140, 0, 78) mm, principal inertia 29400 / 32100 / 36500 kg·mm². The motor is not a separate CAD solid.
- Optional CAD regeneration: run `python Scripts/generate_cad.py` with CadQuery installed; this writes to `Scripts/CAD/`. Both original STEP models are already supplied.
- Save independent checkpoints before changing linkage, scope or solver settings. Scripts expect particular tree names, mesh counts and solver states; do not blindly rerun failed or partially completed scripts. Mesh counts can vary with software releases. Original scripts enforce a conservative mesh-size guard for the Student setup.

## Baseline workflow

1. Import `CAD/motor_mount_baseline.step`. Run `01_motor_mount_modal_setup.py` once: geometry scoping, fixed wall, point mass/inertia, 6/3.5 mm mesh and twelve modes.
2. Run `02_motor_mount_modal_baseline.py` for the medium-mesh modal solve. Then `03_motor_mount_modal_mesh_study.py` for the three-level study (8/5, 6/3.5, 4/2.5 mm); retain the fine mesh. Verify frequencies and corresponding mode shapes.
3. Link a Harmonic Response system to the Modal solution. Run `04_motor_mount_harmonic_setup.py`, inspect the model if the legacy damping setter raises an exception. Verify the shared explicit remote point `M3 Motor CG` is attached rigidly to all four motor bores, has the original CG coordinates, carries the 12 kg inertia and is used for both excitation and FRFs. This stage may require manual setup; do not create duplicate force or response objects.
4. `05_motor_mount_modal_check_harmonic_z.py` promotes/checks the explicit shared CG and resolves Modal before the early harmonic sweep. Modal equivalence is required; the early unverified-damping harmonic export is NOT accepted as the reference amplitude. Use native damping for all final comparisons.
5. In Harmonic Analysis Settings, set native damping ratio 0.02, equivalent damping from Modal No, stiffness/mass coefficient zero, **On Demand Expansion Option = No** (not Program Controlled), Store Results At All Frequencies = Yes. If the historical `M3 Explicit modal damping` Commands object is present, suppress it; the original `06b`/`09` scripts expect a suppressed object with that name. Do not issue an additional damping command. Set 40–48 Hz, 80 linear intervals, Z = 1 N; X and Y = 0. Run `06b_motor_mount_native_damping_solve.py`. Inspect solver input for native `DMPRAT,0.02` and the smooth phase transition. The failed explicit APDL attempt was superseded and is not required for reproduction.
6. Run `07_motor_mount_directional_sweep.py` for separate 1 N Z and Y forces and four CG response channels. The broad range is configured 2–200 Hz with 66 intervals; actual exported samples are 5, 8, …, 200 Hz. `08_motor_mount_y_resonance_refinement.py` refines the Y response around 153 Hz at 2% damping.
7. For damping sensitivity, manually set native 0.01 and run `09_motor_mount_damping_sensitivity.py` for Z excitation, 40–48 Hz, 80 intervals. Repeat at 0.05 only after confirming the UI and solver input. The original 5% scripted export was incomplete; the model was manually solved at 5% and then `09b_motor_mount_5pct_export_only.py` exported the existing solution. Do not use the incomplete 5% export.
8. Restore native 0.02, manually set Modal maximum modes to 24, re-solve Modal, and run `10_motor_mount_modal_basis_verification.py` for the common-grid baseline comparison. Archive this project if available. The supplied results do not depend on retaining a native archive.

## Gusseted workflow

9. Create a fresh Modal project and import `CAD/motor_mount_gusseted.step`. Run `11_motor_mount_gusseted_modal.py` for the same three mesh levels and 12 modes. Inspect the first three mode shapes and frequency changes. Fine mesh reference: 48,762 nodes, 27,029 elements.
10. Only if the old Workbench model cannot be reopened, create a fresh Modal project on the gusseted STEP and run `11b_motor_mount_gusseted_recovery.py`. It reconstructs the fine model; compare recovered frequencies with the already exported three-mesh study. Preserve the old exports. Save, close and reopen to confirm recovery before linking Harmonic Response.
11. Link Harmonic Response to the Modal solution and run `12_motor_mount_gusseted_harmonic_setup.py`. If the point mass is still geometry-scoped or internally attached, inspect/promote the remote attachment in Mechanical manually, verify the rigid four-bore explicit CG, and ensure the mass and force use it before solving. Configure native 2% damping and explicit No/Yes expansion/storage options as above. Do not add a competing APDL damping command.
12. Run `13_motor_mount_gusseted_directional_sweep.py` for the common broad-grid comparisons. Verify Modal frequencies after remote-point changes and inspect the solver input for 2% damping. Save a separate broad-sweep archive if desired.
13. Run `14_motor_mount_gusseted_resonance_check.py` for the final 210–240 Hz Z sweep (60 intervals, actual samples 210.5–240 Hz). Confirm the peak near 225.5 Hz and retain the current final Workbench archive. The script replaces the active broad-sweep results; all broad-sweep exports are already retained.

## Post-processing and acceptance

Compare unit-force direct CG amplitudes only on common sampled frequencies or explicitly labeled refined resonance sweeps. Convert displacement mm to µm by multiplying by 1000 and acceleration mm/s² to m/s² by dividing by 1000. Inspect the solver status, native damping and phase, and compare `a = (2πf)^2 u` on each grid. The report's half-power damping estimates use interpolated displacement amplitudes at peak/√2. Keep the original result exports immutable. Results are screening estimates, not physical test validation.

The reproduction workflow documents the original scripts and manual corrections. It is not a tested one-click installer; no ANSYS execution was performed while assembling this package.
