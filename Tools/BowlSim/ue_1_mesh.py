"""Run inside Unreal: turns bowl_section.json into /Game/BowlSim/Meshes/SM_Bowl (true size, 1 unit = 1 cm)."""
import json, math
FOLDER="/Users/alex/UnrealProjects/MyProject/Tools/BowlSim/"
SEG=288
d=json.load(open(FOLDER+"bowl_section.json"))
P,N,film,last,lip=d["P"],d["N"],d["film"],d["last"],d["lip"]
n=len(P); S=[0.0]
for a,b in zip(P,P[1:]): S.append(S[-1]+math.dist(a,b))
slopes=[[(f[min(i+1,last)]-f[max(i-1,0)])/(S[min(i+1,last)]-S[max(i-1,0)]) if i<=last else 0.0 for i in range(n)] for f in film]
def at(arr,s):                                  # value at distance s along the section, held beyond the glaze line
    x=min(max(s/S[-1]*(n-1),0),last); i=min(int(x),last-1); return arr[i]+(arr[i+1]-arr[i])*(x-i)
def line_z(deg):                                # uneven glaze line, smoothly joined
    L=d["line"]; deg%=360
    for (a,p),(b,q) in zip(L,L[1:]+[[360,L[0][1]]]):
        if a<=deg<=b: t=(deg-a)/(b-a); return p+(q-p)*t*t*(3-2*t)
def s_at_z(z):                                  # distance along the section where the outside wall is at height z
    for i in range(lip,n-1):
        if P[i][1]>=z>P[i+1][1]: return S[i]+(S[i+1]-S[i])*(P[i][1]-z)/(P[i][1]-P[i+1][1])
mid=s_at_z(20.0); base=S[last]
def smooth01(x): x=min(1,max(0,x)); return x*x*(3-2*x)
buf=unreal.GeometryScriptSimpleMeshBuffers()
V=[];NN=[];U=[[] for _ in range(8)];T=[]
ang=[360.0*(j%SEG)/SEG for j in range(SEG+1)]; Ls=[s_at_z(line_z(a)) for a in ang]
for i in range(n):
    r,z=P[i]; nr,nz=N[i]; outside=smooth01((S[i]-S[lip]+1.0)/4.0)   # 0 inside, 1 outside, changing over the lip
    for j in range(SEG+1):
        a=math.radians(-ang[j]); c,s=math.cos(a),math.sin(a)        # Unreal is left-handed
        V.append(unreal.Vector(r*c/10,r*s/10,z/10)); NN.append(unreal.Vector(nr*c,nr*s,nz))
        q=S[i] if S[i]<mid else mid+(S[i]-mid)*(base-mid)/(Ls[j]-mid)   # stretch the flow result to meet the real line
        h=[at(f,q) for f in film]; g=[at(f,q) if q<base else 0.0 for f in slopes]
        patch=0.0
        for deg,half,tall in d["patches"]:
            u=abs((ang[j]-deg+180)%360-180)/half; v=(Ls[j]-S[i])/tall
            if u<1.6 and v>-0.5: patch=max(patch,smooth01((1.25-math.hypot(u,max(0,v-0.1)*1.0))/0.5))
        U[0].append(unreal.Vector2D(outside,S[i]/100))
        for k in range(3):
            U[k+1].append(unreal.Vector2D(h[2*k],h[2*k+1])); U[k+4].append(unreal.Vector2D(g[2*k],g[2*k+1]))
        U[7].append(unreal.Vector2D(Ls[j]-S[i],patch))              # mm to the glaze line (+ = glazed), white patch
    if i%10==0: await asyncio.sleep(0)
W=SEG+1
for i in range(n-1):
    for j in range(SEG):
        a,b,c,e=i*W+j,(i+1)*W+j,(i+1)*W+j+1,i*W+j+1
        if i>0: T.append(unreal.IntVector(a,b,e))
        if i<n-2: T.append(unreal.IntVector(e,b,c))
    if i%60==0: await asyncio.sleep(0)
buf.set_editor_property("vertices",V); buf.set_editor_property("normals",NN); buf.set_editor_property("triangles",T)
for k in range(8): buf.set_editor_property("uv%d"%k,U[k])
mesh=unreal.DynamicMesh()
unreal.GeometryScript_MeshEdits.append_buffers_to_mesh(mesh,buf)
path="/Game/BowlSim/Meshes/SM_Bowl"
o=unreal.GeometryScriptCreateNewStaticMeshAssetOptions()
o.set_editor_property("enable_recompute_normals",False); o.set_editor_property("enable_recompute_tangents",False)
o.set_editor_property("enable_nanite",False); o.set_editor_property("enable_collision",False)
if unreal.EditorAssetLibrary.does_asset_exist(path):
    sm=unreal.load_asset(path); w=unreal.GeometryScriptCopyMeshToAssetOptions()
    w.set_editor_property("enable_recompute_normals",False); w.set_editor_property("enable_recompute_tangents",False)
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh,sm,w,unreal.GeometryScriptMeshWriteLOD())
else:
    sm,out=unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh,path,o)
sub=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
bs=sub.get_lod_build_settings(sm,0)
for k,v in dict(use_high_precision_tangent_basis=True,use_full_precision_u_vs=True,generate_lightmap_u_vs=False,recompute_normals=False,recompute_tangents=False,remove_degenerates=False).items(): bs.set_editor_property(k,v)
sub.set_lod_build_settings(sm,0,bs)
unreal.EditorAssetLibrary.save_asset(path)
b=sm.get_bounding_box()
"%s verts=%d tris=%d uvs=%d size=%s..%s"%(sm.get_path_name(),sub.get_number_verts(sm,0),sm.get_num_triangles(0),sub.get_num_uv_channels(sm,0),b.min,b.max)
