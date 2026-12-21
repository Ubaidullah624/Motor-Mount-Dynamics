# ANSYS Mechanical IronPython: export existing manually solved 5% damping case.
# No model settings changes and no solve.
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
def verify_input(path,axis,zeta):
    if not os.path.isfile(path):raise Exception("Missing solver input; damping not verified.")
    with open(path,"r") as f:content=f.read()
    lines=re.findall(r"^\s*dmprat\s*,\s*([^!\r\n,]+)",content,re.I|re.M)
    if len(lines)!=1 or abs(float(lines[0].strip())-zeta)>1e-8:
        raise Exception("Solver input does not confirm exactly one requested DMPRAT.")
    if not re.search(r"^\s*f\s*,\s*\d+\s*,\s*f"+axis.lower()+r"\s*,",content,re.I|re.M):
        raise Exception("Expected excitation axis not found in solver input.")
    print("Solver input verified: "+str(100*zeta)+"% damping and "+axis+" excitation.")
def run():
    aa=[x for x in model.Analyses if "harmonic" in str(x.Name).lower()]
    if len(aa)!=1:raise Exception("Expected exactly one harmonic system.")
    b=aa[0]
    if not done(b.Solution):raise Exception("Solve the harmonic system manually first.")
    rp=named("Motor CG")
    frfs=[("cg_displacement_z",named("CG displacement Z")),("cg_displacement_y",named("CG displacement Y")),("cg_acceleration_z",named("CG acceleration Z")),("cg_acceleration_y",named("CG acceleration Y"))]
    for label,r in frfs:
        if r.RemotePointSelection.ObjectId!=rp.ObjectId:raise Exception("Unexpected result scope.")
    out=os.path.join(os.path.expanduser("~"),"CAE_MotorMount_Results","damping_5pct_manual_export_"+time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out)
    print("Export folder: "+out)
    copyfiles(b,out,"harmonic")
    with open(os.path.join(out,"solver_status.txt"),"w") as f:f.write(str(b.Solution.Status)+"\n")
    verify_input(os.path.join(out,"harmonic_ds.dat"),"Z",.05)
    with open(os.path.join(out,"harmonic_ds.dat"),"r") as f: content=f.read()
    if not re.search(r"^\s*harfrq\s*,\s*40(?:\.0*)?\s*,\s*48(?:\.0*)?\s*$",content,re.M|re.I):
        raise Exception("Expected 40-48 Hz in actual solver input.")
    if not re.search(r"^\s*nsub\s*,\s*80\s*$",content,re.M|re.I):
        raise Exception("Expected 80 intervals in actual solver input.")
    with open(os.path.join(out,"summary.csv"),"w") as summary:
        row(summary,["damping_ratio","excitation_axis","response","peak_frequency_Hz","peak_amplitude_native_units","phase_deg","samples"])
        for label,r in frfs:
            r.Activate();t=r.TabularData;keys=list(t.Keys);cols=[list(t[k]) for k in keys]
            if not cols or len(cols[0])!=80 or any(len(c)!=80 for c in cols):raise Exception("Unexpected frequency table length "+label)
            freq=[num(v) for v in t["Frequency"]];amp=[num(v) for v in t["Amplitude"]];phase=[num(v) for v in t["Phase Angle"]]
            if any(abs(v-(40.1+.1*j))>1e-5 for j,v in enumerate(freq)):raise Exception("Unexpected frequency grid.")
            with open(os.path.join(out,label+".csv"),"w") as f:
                row(f,keys)
                for vals in zip(*cols):row(f,vals)
            i=max(range(len(amp)),key=lambda i:amp[i])
            row(summary,[.05,"Z",label,freq[i],amp[i],phase[i],len(freq)])
            print(label+": peak {0:.9g} at {1:.3f} Hz".format(amp[i],freq[i]))
    frfs[0][1].Activate()
    print("5% NATIVE DAMPING EXPORT COMPLETE. No new solve performed.")
    print("Results folder: "+out)
run()
