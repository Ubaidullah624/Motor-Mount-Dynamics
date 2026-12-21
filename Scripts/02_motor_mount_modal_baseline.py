# Execute in ANSYS Mechanical Scripting editor (IronPython) after setup.
# Solve baseline 6/3.5 mm mesh and export 12 mode frequencies/shape PNGs.
# Mode-shape deformation is normalized, NOT physical forced displacement.
import os,time,csv
model=ExtAPI.DataModel.Project.Model
PREFIX="M3 "
NMODES=12
def named(label):
    l=list(ExtAPI.DataModel.GetObjectsByName(PREFIX+label))
    if len(l)!=1: raise Exception("Missing or duplicate: "+PREFIX+label)
    return l[0]
def ids(x):
    try: return sorted(int(i) for i in x.Ids)
    except Exception: return sorted(int(i) for i in x.Location.Ids)
def csvline(f,values):
    f.write(",".join('"'+str(v).replace('"','""')+'"' for v in values)+"\n")
def plot(r,path):
    try:
        r.Activate()
        Graphics.Camera.SetFit()
        s=Ansys.Mechanical.Graphics.GraphicsImageExportSettings()
        s.Width=1600
        s.Height=1000
        s.CurrentGraphicsDisplay=False
        Graphics.ExportImage(path,GraphicsImageExportFormat.PNG,s)
        return True
    except Exception as e:
        print("Plot export unavailable "+str(e))
        return False
def freq_hz(x):
    # Modal tabular data and ReportedFrequency normally use Hz.
    try:
        if hasattr(x,"Unit") and str(x.Unit).lower() not in ("hz",""):
            return None
        return float(x.Value)
    except Exception:
        try:
            s=str(x).strip().replace("["," ").replace("]"," ").split()
            if len(s)>1 and s[1].lower()!="hz": return None
            return float(s[0])
        except Exception: return None
def run():
    if len(model.Analyses)!=1 or "modal" not in str(model.Analyses[0].Name).lower():
        raise Exception("Expected one Modal analysis.")
    a=model.Analyses[0]; sol=a.Solution
    pm=named("Motor inertia"); fix=named("Fixed wall")
    if pm.Suppressed or fix.Suppressed: raise Exception("Mass or support is suppressed.")
    if ids(pm.Location)!=ids(named("Motor bores").Location): raise Exception("Incorrect motor mass scope.")
    if ids(fix.Location)!=ids(named("Wall rear").Location): raise Exception("Incorrect wall fixed support scope.")
    if str(pm.Behavior).lower()!="rigid": raise Exception("Motor coupling changed.")
    if abs(float(pm.Mass.Value)-12)>1e-5: raise Exception("Mass is not 12 in current kg units.")
    print("Motor mass / CG: "+str(pm.Mass)+" / "+str(pm.XCoordinate)+", "+str(pm.YCoordinate)+", "+str(pm.ZCoordinate))
    print("Motor inertia: "+str(pm.MassMomentOfInertiaX)+", "+str(pm.MassMomentOfInertiaY)+", "+str(pm.MassMomentOfInertiaZ))
    print("Fixed rear wall face ID(s): "+str(ids(fix.Location)))
    print("Motor hole face IDs: "+str(ids(pm.Location)))
    if int(a.AnalysisSettings.MaximumModesToFind)!=NMODES: raise Exception("Expected twelve requested modes.")
    md=ExtAPI.DataModel.MeshDataByName("Global")
    nn=int(md.NodeCount); ne=int(md.ElementCount)
    if max(nn,ne)>120000 or min(nn,ne)<=0: raise Exception("Invalid mesh size.")
    print("Nodes: {0}; elements: {1}".format(nn,ne))
    results=[]
    for i in range(1,NMODES+1):
        label="Mode {0:02d}".format(i)
        existing=list(ExtAPI.DataModel.GetObjectsByName(PREFIX+label))
        if len(existing)>1: raise Exception("Duplicate "+label)
        if existing: r=existing[0]
        else:
            r=sol.AddTotalDeformation()
            r.Name=PREFIX+label
        r.Mode=i
        results.append(r)
    out=os.path.join(os.path.expanduser("~"),"CAE_MotorMount_Results","baseline_modal_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Output folder: "+out)
    print("Solving modal eigenvalue problem; please wait.")
    sol.Solve(True)
    status=str(sol.Status)
    with open(os.path.join(out,"solver_status.txt"),"w") as f:
        f.write("Solver status: "+status+"\nNodes: "+str(nn)+"\nElements: "+str(ne)+"\nRequested modes: "+str(NMODES)+"\n")
        f.write("Motor mass: "+str(pm.Mass)+"\nFixed rear wall face IDs: "+str(ids(fix.Location))+"\n")
    print("Solver status: "+status)
    if status.lower().split(".")[-1] not in ("done","solved","completed","uptodate","up to date","up_to_date"):
        print("No result export: check Solution Information.")
        return
    sol.EvaluateAllResults()
    # Read full solver-generated frequency table where exposed.
    table={}
    try:
        r=results[0]; r.Activate()
        modes=list(r.TabularData["Mode"])
        freqs=list(r.TabularData["Frequency"])
        for m,f in zip(modes,freqs):
            hz=freq_hz(f)
            if hz is not None: table[int(m)]=hz
    except Exception as ex:
        print("Tabular frequency access unavailable; use ReportedFrequency: "+str(ex))
    with open(os.path.join(out,"modal_frequencies.csv"),"w") as f:
        csvline(f,["mode","frequency_hz","frequency_source","nodes","elements","global_mm","local_mm","png_exported"])
        for i,r in enumerate(results,1):
            hz=table.get(i,None); source="TabularData"
            if hz is None:
                source="ReportedFrequency"
                try: hz=freq_hz(r.ReportedFrequency)
                except Exception: hz=None
            if hz is None:
                print("Frequency unavailable for mode "+str(i)); source="unavailable"
            elif hz<=0:
                print("CHECK non-positive frequency for mode "+str(i)+": "+str(hz))
            else:
                print("Mode {0:02d}: {1:.6f} Hz".format(i,hz))
            ok=plot(r,os.path.join(out,"mode_{0:02d}.png".format(i))) if hz is not None else False
            csvline(f,[i,"" if hz is None else hz,source,nn,ne,6,3.5,ok])
    results[0].Activate()
    print("BASELINE MODAL EXPORT COMPLETE: "+out)
    print("Read all twelve frequencies and check mode shapes before selecting harmonic range.")
    print("Mode shape legend is normalized eigenvector magnitude, not actual motor displacement.")
run()
