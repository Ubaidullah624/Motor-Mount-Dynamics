# Execute in ANSYS Mechanical Scripting editor (IronPython).
# Explicit shared CG, recheck fine-mesh modal solution, then baseline Z FRFs.
# No harmonic solve unless modal equivalence and scope checks pass.
import os,time,shutil
model=ExtAPI.DataModel.Project.Model
from Ansys.Mechanical.DataModel.Enums import GeometryDefineByType
REF=[44.08976448,152.702706661,306.353685101,1229.59765554,2132.05827843,2196.27371298,2221.31467824,2485.77975644,2738.73518257,3163.67362094,3228.74455554,3363.93674456]
TOL_PERCENT=.5
def named(label):
    l=list(ExtAPI.DataModel.GetObjectsByName("M3 "+label))
    if len(l)!=1: raise Exception("Missing or duplicate M3 "+label)
    return l[0]
def analysis(term):
    a=[x for x in model.Analyses if term in str(x.Name).lower()]
    if len(a)!=1: raise Exception("Missing or duplicate "+term)
    return a[0]
def ids(x):return sorted(int(i) for i in x.Ids)
def num(x):
    try:return float(x.Value)
    except Exception:return float(str(x).strip().split()[0])
def near(x,y,tol=1e-5):return abs(num(x)-y)<tol
def done(sol):return str(sol.Status).lower().split(".")[-1] in ("done","solved","completed","uptodate","up to date","up_to_date")
def row(f,vals):
    f.write(",".join('"'+str(x).replace('"','""')+'"' for x in vals)+"\n")
def log(a,out,label):
    for d in [str(a.WorkingDir),str(a.AnalysisSettings.SolverFilesDirectory)]:
        try:
            p=os.path.join(d,"solve.out")
            if os.path.isfile(p):shutil.copyfile(p,os.path.join(out,label+"_solve.out"));return
        except Exception:pass
def plot(r,path):
    try:
        r.Activate()
        s=Ansys.Mechanical.Graphics.GraphicsImageExportSettings()
        s.Width=1600;s.Height=1000;s.CurrentGraphicsDisplay=False
        Graphics.ExportImage(path,GraphicsImageExportFormat.PNG,s)
    except Exception as e: print("Optional graphic export failed: "+str(e))
def table(r,path):
    r.Activate()
    t=r.TabularData
    keys=list(t.Keys)
    if not keys: raise Exception("No tabular columns for "+r.Name)
    cols=[list(t[k]) for k in keys]
    count=len(cols[0])
    if not count or any(len(c)!=count for c in cols):raise Exception("Invalid tabular data for "+r.Name)
    with open(path,"w") as f:
        row(f,keys)
        for vals in zip(*cols):row(f,vals)
    print(r.Name+": "+str(count)+" rows; columns "+str(keys))
def run():
    if len(model.Analyses)!=2:raise Exception("Expected two linked analyses.")
    a=analysis("modal");b=analysis("harmonic")
    pm=named("Motor inertia");fix=named("Fixed wall");bores=named("Motor bores")
    force=named("Motor excitation")
    frfs=[("cg_displacement_z",named("CG displacement Z")),("cg_displacement_y",named("CG displacement Y")),("cg_acceleration_z",named("CG acceleration Z"))]
    if pm.Suppressed or fix.Suppressed or force.Suppressed:raise Exception("Mass, support or force suppressed.")
    if ids(fix.Location)!=ids(named("Wall rear").Location):raise Exception("Wall scope changed.")
    if not near(pm.Mass,12):raise Exception("Motor mass changed.")
    inertia=[num(getattr(pm,"MassMomentOfInertia"+x)) for x in "XYZ"]
    if any(abs(x-y)>1 for x,y in zip(inertia,[29400.,32100.,36500.])):raise Exception("Unexpected motor inertia; check kg mm^2 unit system.")
    if not near(model.Mesh.ElementSize,4) or not near(named("Bore sizing").ElementSize,2.5):
        raise Exception("Expected 4/2.5 mm fine mesh.")
    if int(a.AnalysisSettings.MaximumModesToFind)!=12:raise Exception("Expected twelve modes.")
    s=b.AnalysisSettings
    if str(s.SolutionMethod)!="ModeSuperposition" or not near(s.RangeMinimum,5) or not near(s.RangeMaximum,200) or not near(s.DampingRatio,.02) or int(s.SolutionIntervals)!=390:
        raise Exception("Harmonic settings changed.")
    rp=pm.RemotePoint
    if rp is None:raise Exception("Motor remote point missing.")
    if "internal" in str(rp.Name).lower():
        print("Promoting internal point mass attachment to explicit shared remote point.")
        pm.PromoteToRemotePoint()
        rp=pm.RemotePoint
    if rp is None or "internal" in str(rp.Name).lower():
        raise Exception("Promotion did not produce an explicit remote point. No solve; inspect Remote Points tree.")
    rp.Name="M3 Motor CG"
    if ids(rp.Location)!=ids(bores.Location) or str(rp.Behavior).lower()!="rigid":
        raise Exception("Remote coupling changed.")
    for p,v in [("XCoordinate",140),("YCoordinate",0),("ZCoordinate",78)]:
        if not near(getattr(rp,p),v):raise Exception("Remote CG changed: "+p)
    if not near(pm.Mass,12) or any(abs(num(getattr(pm,"MassMomentOfInertia"+x))-y)>1e-6 for x,y in zip("XYZ",inertia)):
        raise Exception("Mass/inertia changed on promotion.")
    force.Location=rp
    for axis,value in [("X",0),("Y",0),("Z",1)]:
        vals=list(getattr(force,axis+"Component").Output.DiscreteValues)
        if not vals or any(not near(v,value) for v in vals):raise Exception("Motor force changed: "+axis)
    for val in force.ZPhaseAngle.Output.DiscreteValues:
        if not near(val,0):raise Exception("Unexpected Z excitation phase.")
    for label,r in frfs:
        r.ScopingMethod=GeometryDefineByType.RemotePoint
        r.RemotePointSelection=rp
        if r.RemotePointSelection is None or r.RemotePointSelection.ObjectId!=rp.ObjectId:raise Exception("Invalid FRF scope "+label)
    print("Explicit shared point: "+rp.Name+"; ID "+str(rp.ObjectId)+"; 4 rigid bores; CG (140,0,78) mm.")
    print("Force location: "+str(force.Location)+"; scope assigned to shared CG.")
    md=ExtAPI.DataModel.MeshDataByName("Global")
    nn=int(md.NodeCount);ne=int(md.ElementCount)
    if nn!=43507 or ne!=24098:raise Exception("Fine mesh node/element count changed: "+str((nn,ne)))
    out=os.path.join(os.path.expanduser("~"),"CAE_MotorMount_Results","baseline_harmonic_z_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Export folder: "+out)
    with open(os.path.join(out,"setup.txt"),"w") as f:
        f.write("Shared point: "+rp.Name+"\nMass: "+str(pm.Mass)+"\nInertias: "+str(inertia)+" kg mm^2\nNodes: "+str(nn)+"\nElements: "+str(ne)+"\nZ force: 1 N, 0 deg\nDamping: 0.02\nSweep: 5-200 Hz, 390 intervals, mode superposition\n")
    print("Re-solving linked Modal system...")
    a.Solution.Solve(True)
    print("Modal solver status: "+str(a.Solution.Status))
    try:log(a,out,"modal")
    except Exception as e:print("Modal log export failed: "+str(e))
    if not done(a.Solution):raise Exception("Modal solve incomplete. No harmonic solve.")
    a.Solution.EvaluateAllResults()
    r=named("Mode 01");r.Activate()
    t=r.TabularData
    data=dict((int(m),num(f)) for m,f in zip(list(t["Mode"]),list(t["Frequency"])))
    passed=True
    with open(os.path.join(out,"modal_recheck.csv"),"w") as f:
        row(f,["mode","original_fine_frequency_hz","linked_frequency_hz","absolute_change_pct","within_0_5_pct"])
        for i,ref in enumerate(REF,1):
            if i not in data:raise Exception("Missing mode "+str(i))
            hz=data[i];d=abs(hz/ref-1)*100
            row(f,[i,ref,hz,d,d<=TOL_PERCENT])
            if i<=3: print("Mode {0}: {1:.6f} Hz; change {2:.4f}%".format(i,hz,d))
            if i<=3 and d>TOL_PERCENT:passed=False
    for i in range(1,4):plot(named("Mode %02d"%i),os.path.join(out,"linked_mode_%02d.png"%i))
    if not passed:raise Exception("First three frequencies do not meet 0.5% equivalence. No harmonic solve.")
    print("MODAL RECHECK PASSED. Solving linked baseline Z harmonic response...")
    b.Solution.Solve(True)
    status=str(b.Solution.Status)
    with open(os.path.join(out,"harmonic_status.txt"),"w") as f:f.write(status+"\n")
    print("Harmonic solver status: "+status)
    try:log(b,out,"harmonic")
    except Exception as e:print("Harmonic log export failed: "+str(e))
    if not done(b.Solution):raise Exception("Harmonic solve incomplete. Send solver messages.")
    b.Solution.EvaluateAllResults()
    failed=[]
    for label,r in frfs:
        try:table(r,os.path.join(out,label+".csv"))
        except Exception as e:failed.append(label);print("FRF export failed "+label+": "+str(e))
        for p in ["MaximumAmplitude","FrequencyAtMaximumAmplitude","PhaseAngleAtMaximumAmplitude"]:
            try:print(r.Name+" "+p+": "+str(getattr(r,p)))
            except Exception:pass
    frfs[0][1].Activate()
    if failed:print("SOLVED; partial export. Missing "+str(failed))
    else:print("BASELINE Z HARMONIC EXPORT COMPLETE.")
    print("Results folder: "+out)
run()
