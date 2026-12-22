"""Run inside Unreal: turns bowl_section.json into /Game/BowlSim/Meshes/SM_Bowl (true size, 1 unit = 1 cm).
A hand-thrown rim is never a perfect circle: the small unevenness measured in Alex's photos is built into the shape.
UV0 = distance along the section from the middle of the inside (over the lip, down to the middle of the base) times the direction, in units of 100 mm."""
import json, math
FOLDER=unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+"Tools/BowlSim/"
SEG=512
d=json.load(open(FOLDER+"bowl_section.json")); P,N,lip=d["P"],d["N"],d["lip"]; n=len(P); S=[0.0]
for a,b in zip(P,P[1:]): S.append(S[-1]+math.dist(a,b))
# rim out-of-round in mm, by number of waves round the bowl (sizes measured from the photos; where the waves start is a guess)
RIM=[(2,.215,.7),(3,.04,2.1),(4,.09,4.0),(5,.05,1.3),(6,.07,5.2),(7,.06,.4),(8,.03,3.3)]
WAVE=[(2,.13,2.6),(3,.07,.9),(5,.035,3.9),(7,.02,1.7)]       # height of the lip, mm (estimate)
cs=[(math.cos(2*math.pi*j/SEG),math.sin(2*math.pi*j/SEG)) for j in range(SEG)]
dr=[sum(a*math.cos(k*2*math.pi*j/SEG+p) for k,a,p in RIM) for j in range(SEG)]; dz=[sum(a*math.cos(k*2*math.pi*j/SEG+p) for k,a,p in WAVE) for j in range(SEG)]
G=[]
for r,z in P:
    t=min(max(z/P[lip][1],0),1); w=t*t*(3-2*t); G.append([((r+dr[j]*w)*cs[j][0],(r+dr[j]*w)*cs[j][1],z+dz[j]*w*t) for j in range(SEG)])
V=[];NN=[];U=[];T=[]
for i in range(n):
    a,b=max(i-1,0),min(i+1,n-1); pole=P[i][0]<0.01
    for j in range(SEG+1):
        k=j%SEG; x,y,z=G[i][k]
        if pole: nx,ny,nz=0,0,(1 if i==0 else -1)
        else:
            p,q=G[a][k],G[b][k]; e,f=G[i][k-1],G[i][(k+1)%SEG]; ax,ay,az=q[0]-p[0],q[1]-p[1],q[2]-p[2]; bx,by,bz=f[0]-e[0],f[1]-e[1],f[2]-e[2]
            nx,ny,nz=ay*bz-az*by,az*bx-ax*bz,ax*by-ay*bx; l=math.sqrt(nx*nx+ny*ny+nz*nz) or 1; nx,ny,nz=nx/l,ny/l,nz/l
        V.append(unreal.Vector(x/10,y/10,z/10)); NN.append(unreal.Vector(nx,ny,nz)); U.append(unreal.Vector2D(S[i]*cs[k][0]/100,S[i]*cs[k][1]/100))
    if i%10==0: await asyncio.sleep(0)
W=SEG+1
for i in range(n-1):
    for j in range(SEG):
        a,b,c,e=i*W+j,(i+1)*W+j,(i+1)*W+j+1,i*W+j+1
        if i>0: T.append(unreal.IntVector(a,e,b))
        if i<n-2: T.append(unreal.IntVector(e,c,b))
    if i%60==0: await asyncio.sleep(0)
buf=unreal.GeometryScriptSimpleMeshBuffers()
for k,v in (("vertices",V),("normals",NN),("triangles",T),("uv0",U)): buf.set_editor_property(k,v)
mesh=unreal.DynamicMesh(); unreal.GeometryScript_MeshEdits.append_buffers_to_mesh(mesh,buf)
path="/Game/BowlSim/Meshes/SM_Bowl"
if unreal.EditorAssetLibrary.does_asset_exist(path):
    sm=unreal.load_asset(path); w=unreal.GeometryScriptCopyMeshToAssetOptions()
    w.set_editor_property("enable_recompute_normals",False); w.set_editor_property("enable_recompute_tangents",False)
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh,sm,w,unreal.GeometryScriptMeshWriteLOD())
else:
    o=unreal.GeometryScriptCreateNewStaticMeshAssetOptions()
    for k in ("enable_recompute_normals","enable_recompute_tangents","enable_nanite","enable_collision"): o.set_editor_property(k,False)
    sm,out=unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh,path,o)
sub=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); bs=sub.get_lod_build_settings(sm,0)
for k,v in dict(use_high_precision_tangent_basis=True,use_full_precision_u_vs=True,generate_lightmap_u_vs=False,recompute_normals=False,recompute_tangents=False,remove_degenerates=False).items(): bs.set_editor_property(k,v)
sub.set_lod_build_settings(sm,0,bs); unreal.EditorAssetLibrary.save_asset(path); b=sm.get_bounding_box()
"%s verts=%d tris=%d uvs=%d size=%s..%s"%(sm.get_path_name(),sub.get_number_verts(sm,0),sm.get_num_triangles(0),sub.get_num_uv_channels(sm,0),b.min,b.max)
