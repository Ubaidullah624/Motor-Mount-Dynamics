# ANSYS Mechanical Scripting editor (IronPython).
# Linked gusseted Modal + Harmonic Response. Setup only; no solve.
# Saved modal mesh study must be available before changing the mass scoping.
model=ExtAPI.DataModel.Project.Model
from Ansys.Mechanical.DataModel.Enums import HarmonicMethod, GeometryDefineByType, NormalOrientationType, FrequencySpacingType

def named(label):
    a=list(ExtAPI.DataModel.GetObjectsByName("M3 "+label))
    if len(a)!=1: raise Exception("Missing or duplicate M3 "+label)
    return a[0]
def q(v,u): return Quantity("{0} [{1}]".format(v,u))
def ids(x): return sorted(int(i) for i in x.Ids)
def near(v,ref,tol=1e-5): return abs(float(v)-ref)<tol
def unique_analysis(term):
    a=[x for x in model.Analyses if term in str(x.Name).lower()]
    if len(a)!=1: raise Exception("Expected exactly one "+term+" analysis.")
    return a[0]
def check_remote(rp,bores):
    if ids(rp.Location)!=ids(bores.Location): raise Exception("Remote point bore scope incorrect.")
    if str(rp.Behavior).lower()!="rigid": raise Exception("Remote point must be rigid.")
    for p,v in [("XCoordinate",140),("YCoordinate",0),("ZCoordinate",78)]:
        if not near(getattr(rp,p).Value,v): raise Exception("Remote point coordinate changed: "+p)
def run():
    if len(model.Analyses)!=2: raise Exception("Expected linked Modal and Harmonic systems.")
    a=unique_analysis("modal"); b=unique_analysis("harmonic")
    pm=named("Motor inertia"); bores=named("Motor bores"); fix=named("Fixed wall")
    if pm.Suppressed or fix.Suppressed: raise Exception("Motor or support suppressed.")
    if ids(fix.Location)!=ids(named("Wall rear").Location): raise Exception("Wall scope changed.")
    if not near(pm.Mass.Value,12): raise Exception("Expected 12 kg motor.")
    if int(a.AnalysisSettings.MaximumModesToFind)!=12: raise Exception("Expected 12 modes for gusseted comparison.")
    if not near(model.Mesh.ElementSize.Value,4) or not near(named("Bore sizing").ElementSize.Value,2.5):
        raise Exception("Expected 4/2.5 mm fine mesh. Use mm kg N s units.")
    md=ExtAPI.DataModel.MeshDataByName("Global")
    if int(md.NodeCount)!=48762 or int(md.ElementCount)!=27029:raise Exception("Expected verified gusseted fine mesh.")
    if len(ids(bores.Location))!=4: raise Exception("Expected four motor bores.")
    for label in ["Motor excitation","CG displacement Z","CG displacement Y","CG acceleration Z"]:
        if list(ExtAPI.DataModel.GetObjectsByName("M3 "+label)):
            raise Exception("Already has M3 "+label+"; do not run twice.")
    if list(ExtAPI.DataModel.GetObjectsByType(DataModelObjectCategory.RemoteForce)):
        raise Exception("Existing remote force; inspect before running.")
    # Capture original mass and inertia values before promoting.
    mass0=str(pm.Mass)
    inertia0=[str(getattr(pm,"MassMomentOfInertia"+s)) for s in "XYZ"]
    rp=pm.RemotePoint
    if rp is None or "internal" in str(rp.Name).lower():
        if ids(pm.Location)!=ids(bores.Location) or str(pm.Behavior).lower()!="rigid":
            raise Exception("Original point mass scoping/behavior changed.")
        for p,v in [("XCoordinate",140),("YCoordinate",0),("ZCoordinate",78)]:
            if not near(getattr(pm,p).Value,v): raise Exception("Motor coordinate changed.")
        pm.PromoteToRemotePoint()
        rp=pm.RemotePoint
        if rp is None or "internal" in str(rp.Name).lower(): raise Exception("Promotion did not link the explicit point mass; inspect tree.")
        rp.Name="M3 Motor CG"
    check_remote(rp,bores)
    if str(pm.Mass)!=mass0 or [str(getattr(pm,"MassMomentOfInertia"+s)) for s in "XYZ"]!=inertia0:
        raise Exception("Motor mass or inertia changed during promotion.")
    print("Shared remote point verified: "+rp.Name+"; rigid, 4 bores, CG (140,0,78) mm.")
    print("Motor mass: "+mass0+"; inertia: "+str(inertia0))
    s=b.AnalysisSettings
    if str(s.SolutionMethod)!="ModeSuperposition":raise Exception("Expected linked Mode Superposition method.")
    s.RangeMaximum=q(200,"Hz")
    s.RangeMinimum=q(2,"Hz")
    s.FrequencySpacing=FrequencySpacingType.Linear
    s.ClusterResults=False
    s.SolutionIntervals=66
    # Native damping must be set manually in Details after setup.
    print("Harmonic settings: "+str(s.SolutionMethod)+", "+str(s.RangeMinimum)+" to "+str(s.RangeMaximum)+", intervals "+str(s.SolutionIntervals)+", damping "+str(s.DampingRatio))
    created=[]
    try:
        # Apply excitation to the very same remote point carrying motor inertia.
        f=b.AddRemoteForce(); created.append(f)
        f.Name="M3 Motor excitation"
        f.Location=rp
        f.DefineBy=LoadDefineBy.Components
        for axis,val in [("X",0),("Y",0),("Z",1)]:
            c=getattr(f,axis+"Component")
            c.Output.DiscreteValues=[q(val,"N")]
            if val != 0:
                ph=getattr(f,axis+"PhaseAngle")
                print("Active component phase (expected default zero): "+str(list(ph.Output.DiscreteValues)))
            print("Force "+axis+": "+str(list(c.Output.DiscreteValues)))
        # FRFs at motor center (not maximum over unrelated geometry).
        for label,make,ori in [
          ("CG displacement Z",b.Solution.AddDeformationFrequencyResponse,NormalOrientationType.ZAxis),
          ("CG displacement Y",b.Solution.AddDeformationFrequencyResponse,NormalOrientationType.YAxis),
          ("CG acceleration Z",b.Solution.AddAccelerationFrequencyResponse,NormalOrientationType.ZAxis),
          ("CG acceleration Y",b.Solution.AddAccelerationFrequencyResponse,NormalOrientationType.YAxis)]:
            r=make(); created.append(r); r.Name="M3 "+label
            r.ScopingMethod=GeometryDefineByType.RemotePoint
            r.RemotePointSelection=rp
            r.NormalOrientation=ori
            if r.RemotePointSelection is None or r.RemotePointSelection.ObjectId!=rp.ObjectId:
                raise Exception("FRF remote point scoping unsuccessful: "+r.Name)
            print("Created "+r.Name+" at "+rp.Name)
    except Exception:
        for obj in reversed(created):
            try: obj.Delete()
            except Exception: pass
        print("New harmonic load/results removed. Shared remote point/settings remain. Inspect error before retry.")
        raise
    print("GUSSETED HARMONIC SETUP COMPLETE. NO SOLVE YET.")
    print("Next: manually set native 2% damping, On Demand Expansion No, and Store Results At All Frequencies Yes. Then run script 13.")
    f.Activate()
run()
