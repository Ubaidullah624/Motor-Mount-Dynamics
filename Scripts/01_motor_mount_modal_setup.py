# ANSYS Mechanical Scripting editor (IronPython). Run once on the baseline
# Modal model with no existing supports or point masses. Does not solve.
import math
model = ExtAPI.DataModel.Project.Model
PREFIX = "M3 "
GLOBAL_MM = 6.0
LOCAL_MM = 3.5
MAX_COUNT = 120000
NMODES = 12

def q(v,u):
    return Quantity("{0} [{1}]".format(v,u))

def xyz(f):
    p=f.Centroid
    try: return tuple(float(p[i]) for i in range(3))
    except Exception: return (float(p.X),float(p.Y),float(p.Z))

def select(ids):
    si=ExtAPI.SelectionManager.CreateSelectionInfo(SelectionTypeEnum.GeometryEntities)
    si.Ids=list(ids)
    return si

def run():
    if len(model.Analyses)!=1 or "modal" not in str(model.Analyses[0].Name).lower():
        raise Exception("Expected a single Modal analysis. Stop and inspect the tree.")
    a=model.Analyses[0]
    gb=[]
    for asm in ExtAPI.DataModel.GeoData.Assemblies:
        for part in asm.Parts:
            gb.extend(list(part.Bodies))
    if len(gb)!=1: raise Exception("Expected one baseline CAD solid.")
    g=gb[0]
    ref=593157.6112004805
    scale=min([1.,1000.,10.,25.4,304.8,.001],key=lambda s:abs(float(g.Volume)*s**3/ref-1))
    v=float(g.Volume)*scale**3
    if abs(v/ref-1)>.005: raise Exception("Incorrect baseline STEP volume/scale: "+str(v))
    faces=list(g.Faces)
    def c(f): return tuple(val*scale for val in xyz(f))
    def area(f): return float(f.Area)*scale**2
    def kind(f,k): return k in str(f.SurfaceType).lower()
    def close(x,y): return abs(x-y)<.2
    print("Baseline CAD volume {0:.3f} mm3; bracket mass {1:.5f} kg at assumed density 7850.".format(v,v*7.85e-6))
    for f in faces:
        print("Face {0} {1} center(mm) {2} area(mm2) {3:.3f}".format(f.Id,f.SurfaceType,c(f),area(f)))

    groups={}
    def add(name,pred,expected):
        fs=[f for f in faces if pred(f)]
        s=sum(area(f) for f in fs)
        if not fs or abs(s/expected-1)>.015:
            raise Exception("Geometry scope invalid: "+name+" area "+str(s))
        groups[name]=[int(f.Id) for f in fs]
        print("Verified "+name+": "+str(groups[name]))
    add("Wall rear",lambda f:kind(f,"plane") and close(c(f)[0],-10),21600-4*math.pi*5.5**2)
    add("Wall bores",lambda f:kind(f,"cyl") and close(c(f)[0],-5),4*2*math.pi*5.5*10)
    add("Motor bores",lambda f:kind(f,"cyl") and close(c(f)[2],4),4*2*math.pi*5.5*8)
    add("Shelf top",lambda f:kind(f,"plane") and close(c(f)[2],8),50000-4*math.pi*5.5**2)
    add("Shelf tip",lambda f:kind(f,"plane") and close(c(f)[0],240),1600.)
    # Check each motor and wall hole before any creation.
    for x in (90.,190.):
        for y in (-50.,50.):
            add("Motor bore {0:g} {1:g}".format(x,y),lambda f:kind(f,"cyl") and close(c(f)[2],4) and math.hypot(c(f)[0]-x,c(f)[1]-y)<5.7,2*math.pi*5.5*8)
    for y in (-65.,65.):
        for z in (-75.,-25.):
            add("Wall bore {0:g} {1:g}".format(y,z),lambda f:kind(f,"cyl") and close(c(f)[0],-5) and math.hypot(c(f)[1]-y,c(f)[2]-z)<5.7,2*math.pi*5.5*10)
    body_objs=list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.Body))
    if len(body_objs)!=1: raise Exception("Expected one Mechanical body.")
    for name in list(groups.keys())+["Bracket","Fixed wall","Motor inertia","Bore sizing"]:
        if list(ExtAPI.DataModel.GetObjectsByName(PREFIX+name)):
            raise Exception("Existing "+PREFIX+name+"; do not run twice.")
    if list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.PointMass)) or list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.FixedSupport)):
        raise Exception("Existing point mass/support; use fresh Modal setup.")

    body_objs[0].Material="Structural Steel"
    if str(body_objs[0].Material)!="Structural Steel": raise Exception("Structural Steel assignment failed.")
    created=[]
    try:
        scopes={}
        for name in sorted(groups):
            obj=model.AddNamedSelection(); created.append(obj)
            obj.Name=PREFIX+name; obj.Location=select(groups[name]); scopes[name]=obj
        obj=model.AddNamedSelection(); created.append(obj)
        obj.Name=PREFIX+"Bracket"; obj.Location=select([int(g.Id)])
        fix=a.AddFixedSupport(); created.append(fix)
        fix.Name=PREFIX+"Fixed wall"; fix.Location=scopes["Wall rear"]
        # Idealize the motor as rigidly attached to four bores. No motor solid.
        pm=model.Geometry.AddPointMass(); created.append(pm)
        pm.Name=PREFIX+"Motor inertia"
        pm.Location=select(groups["Motor bores"])
        pm.Behavior=LoadBehavior.Rigid
        pm.XCoordinate=q(140,"mm"); pm.YCoordinate=q(0,"mm"); pm.ZCoordinate=q(78,"mm")
        pm.Mass=q(12,"kg")
        # Inertias from uniform 140 x 130 x 112 mm equivalent rectangular motor.
        pm.MassMomentOfInertiaX=q(.029444,"kg m^2")
        pm.MassMomentOfInertiaY=q(.032144,"kg m^2")
        pm.MassMomentOfInertiaZ=q(.036500,"kg m^2")
        print("Motor mass: "+str(pm.Mass))
        print("Motor CG: "+str(pm.XCoordinate)+", "+str(pm.YCoordinate)+", "+str(pm.ZCoordinate))
        print("Motor inertia: "+str(pm.MassMomentOfInertiaX)+", "+str(pm.MassMomentOfInertiaY)+", "+str(pm.MassMomentOfInertiaZ))
        print("Motor coupling: "+str(pm.Behavior))
        a.AnalysisSettings.MaximumModesToFind=NMODES
        model.Mesh.ElementOrder=ElementOrder.Quadratic
        model.Mesh.ElementSize=q(GLOBAL_MM,"mm")
        sizing=model.Mesh.AddSizing(); created.append(sizing)
        sizing.Name=PREFIX+"Bore sizing"
        sizing.Location=select(groups["Motor bores"]+groups["Wall bores"])
        sizing.ElementSize=q(LOCAL_MM,"mm")
        model.Mesh.GenerateMesh()
        md=ExtAPI.DataModel.MeshDataByName("Global")
        nn=int(md.NodeCount); ne=int(md.ElementCount)
        print("Mesh: {0} nodes; {1} elements.".format(nn,ne))
        if max(nn,ne)>MAX_COUNT:
            raise Exception("Mesh exceeds conservative Student limit; reduce mesh density.")
    except Exception as exc:
        print("Setup failed: "+str(exc))
        # Remove newly-created objects only, in reverse order.
        for obj in reversed(created):
            try: obj.Delete()
            except Exception: pass
        raise
    print("STAGE 1 MODAL SETUP COMPLETE. Twelve requested modes. NO SOLVE YET.")
    pm.Activate()
run()
