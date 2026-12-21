"""Parametric motor mount concept, dimensions in mm; requires CadQuery."""
from pathlib import Path
import csv
import cadquery as cq
ROOT = Path(__file__).resolve().parent
CAD = ROOT / "CAD"
CAD.mkdir(exist_ok=True)
WIDTH = 200
SHELF_LENGTH = 250
SHELF_THICKNESS = 8
FLANGE_THICKNESS = 10
FLANGE_HEIGHT = 108
STEEL_DENSITY = 7850
MOTOR_HOLES = [(x,y) for x in (90,190) for y in (-50,50)]
WALL_HOLES = [(y,z) for y in (-65,65) for z in (-75,-25)]

def box(x0,y0,z0,dx,dy,dz):
    return cq.Workplane("XY").box(dx,dy,dz,centered=False).translate((x0,y0,z0))

def bracket(gusset=False):
    shelf = box(-10,-100,0,SHELF_LENGTH,WIDTH,SHELF_THICKNESS)
    flange = box(-10,-100,-100,FLANGE_THICKNESS,WIDTH,FLANGE_HEIGHT)
    part = shelf.union(flange)
    if gusset:
        for y in (-82,82):
            # Two 6 mm triangular webs overlap the shelf and flange before fusion.
            web = cq.Workplane("XZ",origin=(0,y,0)).polyline([(-1,-80),(-1,1),(190,1)]).close().extrude(3,both=True)
            part = part.union(web)
    for x,y in MOTOR_HOLES:
        hole = cq.Workplane("XY",origin=(x,y,-1)).circle(5.5).extrude(10)
        part = part.cut(hole)
    for y,z in WALL_HOLES:
        hole = cq.Workplane("YZ",origin=(-11,y,z)).circle(5.5).extrude(12)
        part = part.cut(hole)
    return part.clean()

rows=[]
for label, stiffened in [("baseline",False),("gusseted",True)]:
    part=bracket(stiffened)
    solid=part.val()
    assert len(part.solids().vals())==1 and solid.isValid()
    path=CAD/f"motor_mount_{label}.step"
    cq.exporters.export(part,str(path))
    check=cq.importers.importStep(str(path))
    assert len(check.solids().vals())==1 and check.val().isValid()
    assert abs(check.val().Volume()-solid.Volume())<1e-4
    v=solid.Volume()
    n_cyl=sum(f.geomType()=="CYLINDER" for f in check.val().Faces())
    assert n_cyl==8, (label,n_cyl)
    rows.append([label, v, v*STEEL_DENSITY*1e-9, len(solid.Faces()), n_cyl])
    cq.exporters.export(part,str(CAD/f"motor_mount_{label}.svg"),opt=dict(width=1000,height=700,marginLeft=45,marginTop=35,showAxes=False,showHidden=False,projectionDir=(1,-1.7,1.3)))
with (CAD/"geometry_manifest.csv").open("w",newline="") as f:
    w=csv.writer(f);w.writerow(["design","volume_mm3","bracket_mass_kg","face_count","cylindrical_hole_faces"]);w.writerows(rows)
print(rows)
