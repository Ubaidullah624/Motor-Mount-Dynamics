# ANSYS Mechanical IronPython: gusseted first-resonance check.
# Run after successful script 13. Archive the broad-sweep project first. One Z-axis harmonic run.
import os,time,shutil,math,re
from Ansys.Mechanical.DataModel.Enums import GeometryDefineByType, NormalOrientationType, FrequencySpacingType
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
def verify_input(path,axis):
    if not os.path.isfile(path):raise Exception("Missing solver input; damping not verified.")
    with open(path,"r") as f:content=f.read()
    lines=re.findall(r"^\s*dmprat\s*,\s*([^!\r\n,]+)",content,re.I|re.M)
    if len(lines)!=1 or abs(float(lines[0].strip())-.02)>1e-8:
        raise Exception("Solver input does not confirm exactly one 2% DMPRAT.")
    if not re.search(r"^\s*f\s*,\s*\d+\s*,\s*f"+axis.lower()+r"\s*,",content,re.I|re.M):
        raise Exception("Expected excitation axis not found in solver input.")
    print("Solver input verified: 2% damping and "+axis+" excitation.")
def run():
    aa=[x for x in model.Analyses if "harmonic" in str(x.Name).lower()]
    ma=[x for x in model.Analyses if "modal" in str(x.Name).lower()]
    if len(aa)!=1 or len(ma)!=1:raise Exception("Expected linked gusseted systems.")
    b=aa[0];a=ma[0];s=b.AnalysisSettings
    if str(s.SolutionMethod)!="ModeSuperposition":raise Exception("Expected linked modal basis.")
    if int(a.AnalysisSettings.MaximumModesToFind)!=12:raise Exception("Expected 12 modes.")
    md=ExtAPI.DataModel.MeshDataByName("Global")
    if int(md.NodeCount)!=48762 or int(md.ElementCount)!=27029:raise Exception("Expected gusseted fine mesh.")
    rp=named("Motor CG");pm=named("Motor inertia");force=named("Motor excitation")
    if rp.ObjectId!=pm.RemotePoint.ObjectId:raise Exception("Motor CG scope changed.")
    if force.Location.ObjectId!=rp.ObjectId:raise Exception("Force scope changed.")
    if str(s.OnDemandExpansionOption)!="No" or str(s.StoreResultsAtAllFrequencies)!="AllFrequencies":
        raise Exception("Keep the verified native expansion and storage settings.")
    if str(s.DampingDefineBy)!="DampingRatio":raise Exception("Expected native damping ratio definition.")
    print("Native damping API reports "+str(s.DampingRatio)+"; actual solver input must confirm 2%.")
    cmds=list(ExtAPI.DataModel.GetObjectsByName("M3 Explicit modal damping"))
    if any(not obj.Suppressed for obj in cmds):raise Exception("Explicit APDL damping must be suppressed.")
    # Do not write damping through the legacy scripting setter.
    frfs=[("cg_displacement_z",named("CG displacement Z")),("cg_displacement_y",named("CG displacement Y")),("cg_acceleration_z",named("CG acceleration Z"))]
    for label,r in frfs:
        if r.RemotePointSelection.ObjectId!=rp.ObjectId:raise Exception("FRF scope changed.")
    existing=list(ExtAPI.DataModel.GetObjectsByName("M3 CG acceleration Y"))
    if len(existing)>1:raise Exception("Duplicate Y acceleration results.")
    if existing:r=existing[0]
    else:
        r=b.Solution.AddAccelerationFrequencyResponse()
        r.Name="M3 CG acceleration Y"
        r.ScopingMethod=GeometryDefineByType.RemotePoint
        r.RemotePointSelection=rp
        r.NormalOrientation=NormalOrientationType.YAxis
    if r.RemotePointSelection.ObjectId!=rp.ObjectId or str(r.NormalOrientation)!="YAxis":raise Exception("Y acceleration scope/orientation invalid.")
    frfs.append(("cg_acceleration_y",r))
    s.RangeMaximum=q(240,"Hz")
    s.RangeMinimum=q(210,"Hz")
    s.FrequencySpacing=FrequencySpacingType.Linear
    s.ClusterResults=False
    s.SolutionIntervals=60
    out=os.path.join(os.path.expanduser("~"),"CAE_MotorMount_Results","gusseted_resonance_225Hz_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Export folder: "+out)
    print("Checking existing modal solution before the resonance sweep.")
    if not done(a.Solution): a.Solution.Solve(True)
    if not done(a.Solution):raise Exception("Modal solve incomplete.")
    copyfiles(a,out,"modal")
    a.Solution.EvaluateAllResults()
    mode=named("Mode 01");mode.Activate();t=mode.TabularData
    freqs=dict((int(m),num(v)) for m,v in zip(list(t["Mode"]),list(t["Frequency"])))
    ref=[225.440314695,435.484064797,598.607117291]
    if any(i not in freqs or freqs[i]<=0 for i in range(1,13)):raise Exception("Incomplete modal table.")
    if any(abs(freqs[i+1]/v-1)>.005 for i,v in enumerate(ref)):raise Exception("Gusseted modal frequencies changed after remote point promotion.")
    with open(os.path.join(out,"modal_recheck.csv"),"w") as f:
        row(f,["mode","frequency_Hz"])
        for i in range(1,13):row(f,[i,freqs[i]])
    print("Modal recheck passed.")
    with open(os.path.join(out,"summary.csv"),"w") as summary:
        row(summary,["excitation_axis","response","peak_frequency_Hz","peak_amplitude_native_units","phase_deg","samples"])
        for axis in ["Z"]:
            case=os.path.join(out,axis+"_1N");os.makedirs(case)
            for x in ["X","Y","Z"]:
                val=1 if x==axis else 0
                component=getattr(force,x+"Component")
                component.Output.DiscreteValues=[q(val,"N")]
                vals=list(component.Output.DiscreteValues)
                if not vals or any(abs(num(i)-val)>1e-8 for i in vals):raise Exception("Wrong force component "+x)
            ph=getattr(force,axis+"PhaseAngle")
            vals=list(ph.Output.DiscreteValues)
            if not vals or any(abs(num(i))>1e-8 for i in vals):raise Exception("Expected zero phase for "+axis+" force. Inspect manually.")
            print("Solving "+axis+" 1 N; 60 intervals, 210-240 Hz; 2% native damping.")
            b.Solution.Solve(True)
            with open(os.path.join(case,"solver_status.txt"),"w") as f:f.write(str(b.Solution.Status)+"\n")
            copyfiles(b,case,"harmonic")
            if not done(b.Solution):raise Exception("Harmonic solve incomplete. Inspect solver output.")
            verify_input(os.path.join(case,"harmonic_ds.dat"),axis)
            b.Solution.EvaluateAllResults()
            for label,r in frfs:
                r.Activate();t=r.TabularData;keys=list(t.Keys);cols=[list(t[k]) for k in keys]
                if not cols or len(cols[0])!=60 or any(len(c)!=60 for c in cols):raise Exception("Unexpected frequency table length "+label)
                with open(os.path.join(case,label+".csv"),"w") as f:
                    row(f,keys)
                    for vals in zip(*cols):row(f,vals)
                freq=[num(v) for v in t["Frequency"]];amp=[num(v) for v in t["Amplitude"]];phase=[num(v) for v in t["Phase Angle"]]
                if any(abs(v-(210.5+0.5*j))>1e-5 for j,v in enumerate(freq)):raise Exception("Unexpected frequency grid.")
                i=max(range(len(amp)),key=lambda i:amp[i])
                row(summary,[axis,label,freq[i],amp[i],phase[i],len(freq)])
                summary.flush()
                print(axis+" force / "+label+": sampled peak {0:.9g} at {1:.3f} Hz".format(amp[i],freq[i]))
    frfs[0][1].Activate()
    print("GUSSETED FIRST-RESONANCE CHECK COMPLETE. Model retains Z excitation and 210-240 Hz sweep.")
    print("Results folder: "+out)
run()
