# Structural Dynamics of an Electric Motor Mount

**Ubaidullah — M.Sc. Digital Engineering, Bauhaus-Universität Weimar**

Independent CAE portfolio study | ANSYS Mechanical Student | Python / IronPython | CadQuery

## Engineering problem

A wall-mounted steel bracket supports an idealized 12 kg motor. The original L-shaped support is compared with a concept reinforced by two triangular gussets. The aim is to move the first natural frequency outside an assumed 10–120 Hz excitation band while reducing vibration response with a modest increase in bracket mass.

[Read the technical report (PDF)](Reports/Motor_Mount_Technical_Report.pdf)

![Original and reinforced modal frequencies versus assumed excitation band](Reports/Figures/band.png)

## Model and methods

- Parametric, monolithic steel bracket with eight mounting holes; two 6 mm gussets in the reinforced design.
- E = 200 GPa, Poisson ratio = 0.30, density = 7,850 kg/m³; fixed rear wall flange.
- Rigidly coupled equivalent motor mass and rotary inertia at the shared motor centre of gravity; separate 1 N harmonic Y and Z excitations.
- Three mesh levels for each design, first three frequency sensitivity, twelve extracted modes and a baseline 24-mode comparison.
- Native modal damping (2% reference), 1% and 5% sensitivity, common broad frequency sweeps and local resonance refinement.
- Original CAD, sequential Mechanical scripts and solver-exported frequency-response tables.

## Selected results

| Quantity | Original | Gusseted |
|---|---:|---:|
| First natural frequency | 44.09 Hz | 225.44 Hz |
| Second natural frequency | 152.70 Hz | 435.48 Hz |
| Third natural frequency | 306.35 Hz | 598.61 Hz |
| CAD bracket mass | 4.656 kg | 5.360 kg |
| Peak direct Z displacement, common 5–200 Hz samples | 12.904 µm/N | 0.06055 µm/N |
| Peak direct Y displacement, common 5–200 Hz samples | 1.4361 µm/N | 0.009784 µm/N |
| Refined Z displacement at respective first resonances | 12.940 µm/N | 0.30697 µm/N |

The first frequency increased by 411.32% at a bracket mass penalty of 15.10%. The common sampled Z-response maximum fell by 99.53%; the first-resonance comparison gives a 97.63% displacement reduction. A separate 210–240 Hz sweep confirmed the shifted resonance at 225.5 Hz. The resonance remains present, outside the assumed operating excitation band.

![Direct frequency responses on the common broad sweep](Reports/Figures/broad.png)

![Refined gusseted resonance amplitude and phase](Reports/Figures/resonance.png)

## Engineering interpretation and limitations

First three medium-to-fine natural frequency changes were below 1% for both geometries. Baseline response sensitivity to increasing the modal basis from 12 to 24 modes was very small; the gusseted modal basis was not independently increased. The damping sensitivity used solver-verified native damping. The results are unit-force numerical responses, not measured operating vibration. Real motor loads, joints, damping and installation flexibility are not characterized; static strength, fatigue and production qualification are outside the study. Mode-shape contours show normalized eigenvectors, not physical forced displacements.

## Repository contents

- `CAD/`: original STEP models, geometric manifest and previews.
- `Scripts/`: parametric CAD generator and Mechanical scripts.
- `Results/`: original accepted CSV tables and ANSYS mode-shape contours. See [result index](Results/README.md).
- `Reports/`: final technical report and derived figures.
- [REPRODUCE.md](REPRODUCE.md): execution sequence, manual settings and known recovery issues.

The public portfolio omits native Workbench archives, raw solver logs and superseded diagnostic outputs. The original accepted CSV and PNG exports are preserved.
