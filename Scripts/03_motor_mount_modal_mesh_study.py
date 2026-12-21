# ANSYS Mechanical IronPython. Run after successful baseline Modal solve.
# Three mesh levels; reuse existing medium solution, solve coarse and fine.
# Final model remains on the last attempted mesh. No convergence is assumed.
import os,time,csv,shutil
model=ExtAPI.DataModel.Project.Model
PREFIX="M3 "
CASES=[("medium",6.,3.5),("coarse",8.,5.),("fine",4.,2.5)]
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
    if len(model.Analyses)!=1 or "modal" not in str(model.Analyses[0].Name).lower():raise Exception("Expected existing baseline Modal model only.")
    a=model.Analyses[0];sol=a.Solution
    pm=named("Motor inertia");fix=named("Fixed wall")
    if pm.Suppressed or fix.Suppressed or str(pm.Behavior).lower()!="rigid":raise Exception("Model settings changed.")
    if ids(pm.Location)!=ids(named("Motor bores").Location) or ids(fix.Location)!=ids(named("Wall rear").Location):raise Exception("Scope changed.")
    if abs(float(pm.Mass.Value)-12)>1e-5 or int(a.AnalysisSettings.MaximumModesToFind)!=NMODES:raise Exception("Mass or mode count changed.")
    mesh=model.Mesh;sizing=named("Bore sizing")
    if not done(sol):raise Exception("Baseline must be fully solved first.")
    # Current unit system must remain mm, kg, Hz.
    if abs(float(mesh.ElementSize.Value)-6.)>1e-5 or abs(float(sizing.ElementSize.Value)-3.5)>1e-5:raise Exception("Start on the solved 6/3.5 mm baseline mesh.")
    rs=[named("Mode {0:02d}".format(i)) for i in range(1,NMODES+1)]
    out=os.path.join(os.path.expanduser("~"),"CAE_MotorMount_Results","modal_mesh_study_"+time.strftime("%Y%m%d_%H%M%S"))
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
        if index:sol.Solve(True)
        status=str(sol.Status)
        if not done(sol):
            with open(spath,"a") as f:csvline(f,[case,g,h,nn,ne,status,index==0,False])
            print("STOP: incomplete solver status "+status)
            break
        sol.EvaluateAllResults()
        # The baseline already verified TabularData access in the user's release.
        rs[0].Activate()
        modes=list(rs[0].TabularData["Mode"])
        freqs=list(rs[0].TabularData["Frequency"])
        vals=dict((int(m),hz(v)) for m,v in zip(modes,freqs))
        if any(i not in vals or vals[i]<=0 for i in range(1,NMODES+1)):
            with open(spath,"a") as f:csvline(f,[case,g,h,nn,ne,"FREQUENCY_CHECK_FAILED",index==0,False])
            raise Exception("Incomplete or non-positive frequency table. Check model.")
        with open(csvpath,"a") as f:
            for i in range(1,NMODES+1):csvline(f,[case,g,h,nn,ne,i,vals[i]])
        log=save_log(a,os.path.join(out,case+"_solve.out"))
        with open(spath,"a") as f:csvline(f,[case,g,h,nn,ne,status,index==0,log])
        for i in range(1,4):plot(rs[i-1],os.path.join(out,case+"_mode_{0:02d}.png".format(i)))
        print("{0}: first three frequencies {1:.6f}, {2:.6f}, {3:.6f} Hz".format(case,vals[1],vals[2],vals[3]))
    rs[0].Activate()
    print("MODAL MESH STUDY EXPORT COMPLETE: "+out)
    print("Review frequency stability AND mode shapes before accepting convergence.")
run()
