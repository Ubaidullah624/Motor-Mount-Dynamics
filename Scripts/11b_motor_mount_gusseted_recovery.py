# ANSYS Mechanical IronPython. Fresh gusseted Modal model only.
# Recovery: geometry verification, setup, fine mesh only, and one modal solve.
import math
model = ExtAPI.DataModel.Project.Model
PREFIX = "M3 "
GLOBAL_MM = 4.0
LOCAL_MM = 2.5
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

def setup():
    if len(model.Analyses)!=1 or "modal" not in str(model.Analyses[0].Name).lower():
        raise Exception("Expected a single Modal analysis. Stop and inspect the tree.")
    a=model.Analyses[0]
    gb=[]
    for asm in ExtAPI.DataModel.GeoData.Assemblies:
        for part in asm.Parts:
            gb.extend(list(part.Bodies))
    if len(gb)!=1: raise Exception("Expected one gusseted CAD solid.")
    g=gb[0]
    ref=682748.3038512465
    scale=min([1.,1000.,10.,25.4,304.8,.001],key=lambda s:abs(float(g.Volume)*s**3/ref-1))
    v=float(g.Volume)*scale**3
    if abs(v/ref-1)>.005: raise Exception("Incorrect gusseted STEP volume/scale: "+str(v))
    faces=list(g.Faces)
    def c(f): return tuple(val*scale for val in xyz(f))
    def area(f): return float(f.Area)*scale**2
    def kind(f,k): return k in str(f.SurfaceType).lower()
    def close(x,y): return abs(x-y)<.2
    print("Gusseted CAD volume {0:.3f} mm3; bracket mass {1:.5f} kg at assumed density 7850.".format(v,v*7.85e-6))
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
    print("GUSSETED MODAL SETUP COMPLETE. Twelve requested modes.")
    pm.Activate()
setup()

import os,time,csv,shutil
model=ExtAPI.DataModel.Project.Model
PREFIX="M3 "
CASES=[("fine",4.,2.5)]
MAX_COUNT=120000
NMODES=12

def named(label):
    l=list(ExtAPI.DataModel.GetObjectsByName(PREFIX+label))
    if len(l)!=1: raise Exception("Missing or duplicate: "+PREFIX+label)
    return l[0]
def q(v,u):return Quantity("{0} [{1}]".format(v,u))
def done(sol):return str(sol.Status).lower().split(".")[-1] in ("done","solved","completed","uptodate","up to date","up_to_date")
def ids(x):
    try:return sorted(int(i) for i in x.Ids)
    except Exception:return sorted(int(i) for i in x.Location.Ids)
def hz(x):
    try:
        if hasattr(x,"Unit") and str(x.Unit).lower() not in ("hz",""):raise Exception("Unexpected frequency unit")
        return float(x.Value)
    except Exception:
        s=str(x).strip().replace("["," ").replace("]"," ").split()
        if len(s)>1 and s[1].lower()!="hz":raise Exception("Unexpected frequency unit")
        return float(s[0])
def csvline(f,v):f.write(",".join('"'+str(x).replace('"','""')+'"' for x in v)+"\n")
def plot(r,path):
    try:
        r.Activate();Graphics.Camera.SetFit()
        s=Ansys.Mechanical.Graphics.GraphicsImageExportSettings()
        s.Width=1600;s.Height=1000;s.CurrentGraphicsDisplay=False
        Graphics.ExportImage(path,GraphicsImageExportFormat.PNG,s)
    except Exception as e: print("Plot unavailable: "+str(e))
def save_log(a,path):
    # Optional original text solver log for modal participation information.
    candidates=[]
    for obj,attr in [(a,"WorkingDir"),(a.AnalysisSettings,"SolverFilesDirectory")]:
        try:
            d=str(getattr(obj,attr))
            if d and os.path.isdir(d):candidates.append(os.path.join(d,"solve.out"))
        except Exception:pass
    for p in candidates:
        try:
            if os.path.isfile(p):shutil.copyfile(p,path);return True
        except Exception:pass
    print("Solver log not available through directory API. Frequency export unaffected.")
    return False
def run():
    if len(model.Analyses)!=1 or "modal" not in str(model.Analyses[0].Name).lower():raise Exception("Expected fresh gusseted Modal model only.")
    a=model.Analyses[0];sol=a.Solution
    pm=named("Motor inertia");fix=named("Fixed wall")
    if pm.Suppressed or fix.Suppressed or str(pm.Behavior).lower()!="rigid":raise Exception("Model settings changed.")
    if ids(pm.Location)!=ids(named("Motor bores").Location) or ids(fix.Location)!=ids(named("Wall rear").Location):raise Exception("Scope changed.")
    if abs(float(pm.Mass.Value)-12)>1e-5 or int(a.AnalysisSettings.MaximumModesToFind)!=NMODES:raise Exception("Mass or mode count changed.")
    mesh=model.Mesh;sizing=named("Bore sizing")
    # Current unit system must remain mm, kg, Hz.
    if abs(float(mesh.ElementSize.Value)-4.)>1e-5 or abs(float(sizing.ElementSize.Value)-2.5)>1e-5:raise Exception("Start on the 4/2.5 mm gusseted fine mesh.")
    rs=[]
    for i in range(1,NMODES+1):
        r=sol.AddTotalDeformation();r.Name=PREFIX+"Mode {0:02d}".format(i);r.Mode=i;rs.append(r)
    out=os.path.join(os.path.expanduser("~"),"CAE_MotorMount_Results","gusseted_modal_recovery_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    csvpath=os.path.join(out,"modal_mesh_frequencies.csv")
    spath=os.path.join(out,"mesh_status.csv")
    with open(csvpath,"w") as f:csvline(f,["case","global_mm","local_mm","nodes","elements","mode","frequency_hz"])
    with open(spath,"w") as f:csvline(f,["case","global_mm","local_mm","nodes","elements","solver_status","reused_medium","log_exported"])
    print("Export folder: "+out)
    for index,(case,g,h) in enumerate(CASES):
        if index:
            mesh.ElementSize=q(g,"mm");sizing.ElementSize=q(h,"mm")
            mesh.GenerateMesh()
        md=ExtAPI.DataModel.MeshDataByName("Global");nn=int(md.NodeCount);ne=int(md.ElementCount)
        print("{0}: {1}/{2} mm; {3} nodes, {4} elements.".format(case,g,h,nn,ne))
        if max(nn,ne)>MAX_COUNT or min(nn,ne)<=0:
            with open(spath,"a") as f:csvline(f,[case,g,h,nn,ne,"SKIPPED_MESH_BUDGET",False,False])
            print("STOP: mesh exceeds conservative Student limit. No solve for this case.")
            break
        sol.Solve(True)
        status=str(sol.Status)
        if not done(sol):
            with open(spath,"a") as f:csvline(f,[case,g,h,nn,ne,status,False,False])
            print("STOP: incomplete solver status "+status)
            break
        sol.EvaluateAllResults()
        # The baseline already verified TabularData access in the user's release.
        rs[0].Activate()
        modes=list(rs[0].TabularData["Mode"])
        freqs=list(rs[0].TabularData["Frequency"])
        vals=dict((int(m),hz(v)) for m,v in zip(modes,freqs))
        if any(i not in vals or vals[i]<=0 for i in range(1,NMODES+1)):
            with open(spath,"a") as f:csvline(f,[case,g,h,nn,ne,"FREQUENCY_CHECK_FAILED",False,False])
            raise Exception("Incomplete or non-positive frequency table. Check model.")
        with open(csvpath,"a") as f:
            for i in range(1,NMODES+1):csvline(f,[case,g,h,nn,ne,i,vals[i]])
        log=save_log(a,os.path.join(out,case+"_solve.out"))
        with open(spath,"a") as f:csvline(f,[case,g,h,nn,ne,status,False,log])
        for i in range(1,4):plot(rs[i-1],os.path.join(out,case+"_mode_{0:02d}.png".format(i)))
        print("{0}: first three frequencies {1:.6f}, {2:.6f}, {3:.6f} Hz".format(case,vals[1],vals[2],vals[3]))
        original=[225.440314695,435.484064797,598.607117291]
        with open(os.path.join(out,"recovery_comparison.csv"),"w") as f:
            csvline(f,["mode","original_fine_Hz","recovered_Hz","absolute_change_pct"])
            for i,v in enumerate(original,1):
                change=100*abs(vals[i]/v-1)
                csvline(f,[i,v,vals[i],change])
                print("Mode {0}: recovery difference {1:.5f}%".format(i,change))
        if any(abs(vals[i+1]/v-1)>.01 for i,v in enumerate(original)):
            raise Exception("Rebuilt fine mesh results differ by more than 1%. Inspect before linking harmonic.")
    rs[0].Activate()
    print("GUSSETED FINE MESH RECOVERY EXPORT COMPLETE: "+out)
    print("Compare recovered frequencies with previous verified fine mesh; save project before linking harmonic.")
run()
