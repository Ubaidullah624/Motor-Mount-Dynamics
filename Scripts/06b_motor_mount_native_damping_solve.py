# ANSYS Mechanical IronPython: targeted damping verification, baseline Z force.
# Read-only preflight for manually corrected settings. No changes to the model.
import os,time,shutil,math
model=ExtAPI.DataModel.Project.Model
def named(label):
    l=list(ExtAPI.DataModel.GetObjectsByName("M3 "+label))
    if len(l)!=1:raise Exception("Missing or duplicate M3 "+label)
    return l[0]
def q(v,u):return Quantity("{0} [{1}]".format(v,u))
def num(x):
    try:return float(x.Value)
    except Exception:return float(str(x).split()[0])
def done(s):return str(s.Status).lower().split(".")[-1] in ("done","solved","completed","uptodate","up to date","up_to_date")
def row(f,v):f.write(",".join('"'+str(x).replace('"','""')+'"' for x in v)+"\n")
def copyfiles(b,out,label):
    ds=[]
    for o,k in [(b,"WorkingDir"),(b.AnalysisSettings,"SolverFilesDirectory")]:
        try:
            d=str(getattr(o,k))
            if d not in ds:ds.append(d)
        except Exception:pass
    for name in ["ds.dat","solve.out","file.err","file0.err"]:
        for folder in ds:
            p=os.path.join(folder,name)
            if os.path.isfile(p):
                try:
                    shutil.copyfile(p,os.path.join(out,label+"_"+name))
                    if name=="ds.dat":
                        with open(p,"r") as f:lines=f.readlines()
                        for i,line in enumerate(lines):
                            if any(x in line.upper() for x in ["DMPRAT","MDAMP","DMPSTR","M3_DAMPING_CHECK"]):
                                print("Input line {0}: {1}".format(i+1,line.strip()))
                    break
                except Exception as e:print("Optional file export: "+str(e))
def run():
    aa=[x for x in model.Analyses if "harmonic" in str(x.Name).lower()]
    ma=[x for x in model.Analyses if "modal" in str(x.Name).lower()]
    if len(aa)!=1 or len(ma)!=1:raise Exception("Expected linked baseline systems.")
    b=aa[0];a=ma[0];s=b.AnalysisSettings
    if str(s.SolutionMethod)!="ModeSuperposition":raise Exception("Wrong solution method.")
    if not done(a.Solution):raise Exception("Modal solution must remain valid.")
    rp=named("Motor CG");pm=named("Motor inertia");force=named("Motor excitation")
    if rp.ObjectId!=pm.RemotePoint.ObjectId:raise Exception("Motor CG scope changed.")
    for x,v in [("X",0),("Y",0),("Z",1)]:
        vals=list(getattr(force,x+"Component").Output.DiscreteValues)
        if not vals or any(abs(num(i)-v)>1e-8 for i in vals):raise Exception("Wrong force component "+x)
    frfs=[("cg_displacement_z",named("CG displacement Z")),("cg_displacement_y",named("CG displacement Y")),("cg_acceleration_z",named("CG acceleration Z"))]
    for label,r in frfs:
        if r.RemotePointSelection.ObjectId!=rp.ObjectId:raise Exception("FRF scope changed")
    out=os.path.join(os.path.expanduser("~"),"CAE_MotorMount_Results","damping_native_check_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Export folder: "+out)
    copyfiles(b,out,"previous")
    print("Native damping definition: "+str(s.DampingDefineBy)+"; ratio: "+str(s.DampingRatio))
    print("Expansion option: "+str(s.OnDemandExpansionOption)+"; storage: "+str(s.StoreResultsAtAllFrequencies))
    if str(s.OnDemandExpansionOption)!="No" or str(s.StoreResultsAtAllFrequencies)!="AllFrequencies":
        raise Exception("Set On Demand Expansion Option=No and Store Results At All Frequencies=Yes in Mechanical.")
    if str(s.DampingDefineBy)!="DampingRatio" or abs(num(s.DampingRatio)-.02)>1e-8:
        raise Exception("Set native Damping Ratio=0.02 in Mechanical.")
    if abs(num(s.RangeMinimum)-40)>1e-6 or abs(num(s.RangeMaximum)-48)>1e-6 or int(s.SolutionIntervals)!=80:
        raise Exception("Expected 40-48 Hz, 80 intervals.")
    if not named("Explicit modal damping").Suppressed:
        raise Exception("Suppress explicit APDL command before running.")
    print("Solving 40-48 Hz in 0.1 Hz increments, 2% requested damping.")
    b.Solution.Solve(True)
    status=str(b.Solution.Status)
    with open(os.path.join(out,"solver_status.txt"),"w") as f:f.write(status+"\n")
    copyfiles(b,out,"corrected")
    if not done(b.Solution):raise Exception("Harmonic solve incomplete. Inspect solver output.")
    b.Solution.EvaluateAllResults()
    for label,r in frfs:
        r.Activate();t=r.TabularData;keys=list(t.Keys);cols=[list(t[k]) for k in keys]
        if not cols or len(cols[0])<70 or any(len(c)!=len(cols[0]) for c in cols):raise Exception("Incomplete frequency table "+label)
        with open(os.path.join(out,label+".csv"),"w") as f:
            row(f,keys)
            for vals in zip(*cols):row(f,vals)
        freq=[num(v) for v in t["Frequency"]];amp=[num(v) for v in t["Amplitude"]];phase=[num(v) for v in t["Phase Angle"]]
        i=max(range(len(amp)),key=lambda i:amp[i]);j=min(range(len(freq)),key=lambda i:abs(freq[i]-44.1))
        print(label+": peak {0:.9g} at {1:.3f} Hz; phase at {2:.3f} Hz = {3:.3f} deg".format(amp[i],freq[i],freq[j],phase[j]))
    frfs[0][1].Activate()
    print("DAMPING VERIFICATION EXPORT COMPLETE. Inspect phase and amplitude before using corrected baseline.")
    print("Results folder: "+out)
run()
