import * as THREE from './vendor/three.module.js';

// These pure transforms are also exercised headlessly. They never evolve physics.
export function cadPoint(vertex,origin){return vertex.map((value,index)=>(value-origin[index])/1000)}
export function applyRecordedPose(target,pose){
  target.position.fromArray(pose.position_m);
  const [w,x,y,z]=pose.quaternion_wxyz;target.quaternion.set(x,y,z,w);
}
export function followRecordedPose(camera,orbit,before,after){
  const oldPosition=new THREE.Vector3(...before.position_m),newPosition=new THREE.Vector3(...after.position_m);
  const q=value=>new THREE.Quaternion(value[1],value[2],value[3],value[0]);
  const change=q(after.quaternion_wxyz).multiply(q(before.quaternion_wxyz).invert());
  camera.position.sub(oldPosition).applyQuaternion(change).add(newPosition);
  orbit.target.sub(oldPosition).applyQuaternion(change).add(newPosition);
  camera.up.applyQuaternion(change);
}

export function isFiniteRecordedPose(row){
  const vector=(values,length)=>Array.isArray(values)&&values.length===length&&values.every(Number.isFinite);
  const pose=value=>value&&vector(value.position_m,3)&&vector(value.quaternion_wxyz,4);
  return pose(row)&&Array.isArray(row.wheel_poses)&&row.wheel_poses.length===4&&row.wheel_poses.every(pose)&&
    (!row.camera_pose||(vector(row.camera_pose.position_m,3)&&vector(row.camera_pose.direction_world,3)&&vector(row.camera_pose.up_world,3)));
}
export function replaceRecordedObstacle(group,pose){
  while(group.children.length){const mesh=group.children[0];group.remove(mesh);mesh.geometry?.dispose();mesh.material?.dispose()}
  if(!pose)return;
  const mesh=new THREE.Mesh(new THREE.BoxGeometry(...pose.size_m),new THREE.MeshStandardMaterial({color:'#8b6850',roughness:.8}));
  applyRecordedPose(mesh,pose);group.add(mesh);
}

export async function decodeRecordedJSON(bytes,expected,gzipped=false,decodedExpected=null){
  if(expected){const digest=await crypto.subtle.digest('SHA-256',bytes);const actual=Array.from(new Uint8Array(digest),value=>value.toString(16).padStart(2,'0')).join('');if(actual!==expected)throw Error('Recorded artifact hash mismatch')}
  if(gzipped){
    if(typeof DecompressionStream==='undefined')throw Error('This browser cannot decompress gzip replays. Download the selected raw .json.gz trace using the link below.');
    const stream=new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'));const decoded=await new Response(stream).arrayBuffer();
    return decodeRecordedJSON(decoded,decodedExpected,false);
  }
  return JSON.parse(new TextDecoder().decode(bytes));
}

let solarTransportManifest;
export async function fetchSolarMesh(originalPath,expectedOriginal=null){
  if(!/^results\/solar-(?:service-revision|routed-clearance)\/[^/]+\/assembly-meshes\.json$/.test(originalPath))throw Error('Unsupported native transport path');
  solarTransportManifest??=fetch(new URL('../../results/solar-web-transport/manifest.json?v=8bd0ac97-transport1',import.meta.url)).then(response=>{if(!response.ok)throw Error('Native CAD transport manifest unavailable');return response.json()});
  const manifest=await solarTransportManifest,source='8bd0ac97dd452be9d1249516aef95590d5153730';
  const entry=manifest.files.find(file=>file.original_path===originalPath);
  if(manifest.source_commit!==source||!entry||entry.source_commit!==source||entry.compressed_path!==originalPath+'.gz')throw Error('Native CAD transport/source mapping mismatch');
  if(expectedOriginal&&entry.original_sha256!==expectedOriginal)throw Error('Transport original differs from numerical execution input');
  const response=await fetch(new URL('../../'+entry.compressed_path,import.meta.url));if(!response.ok)throw Error('Compressed native CAD mesh unavailable');
  return decodeRecordedJSON(await response.arrayBuffer(),entry.compressed_sha256,true,entry.original_sha256);
}

async function main(){
  const {OrbitControls}=await import('./vendor/OrbitControls.js');
  const el=id=>document.getElementById(id),base=new URL('../../results/solar-routed-dynamics/',import.meta.url);
  const scene=new THREE.Scene();scene.background=new THREE.Color('#d9e3dd');
  const camera=new THREE.PerspectiveCamera(44,1,.001,30);camera.up.set(0,0,1);
  const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,2));el('view').append(renderer.domElement);
  const orbit=new OrbitControls(camera,renderer.domElement);orbit.enableDamping=true;
  scene.add(new THREE.HemisphereLight(0xffffff,0x55665c,2));const light=new THREE.DirectionalLight(0xffffff,2);light.position.set(-1,-2,4);scene.add(light);
  const terrain=new THREE.Group(),rover=new THREE.Group(),wheelGroup=new THREE.Group(),obstacleWorld=new THREE.Group();scene.add(terrain,rover,wheelGroup,obstacleWorld);
  let summary=[],manifest,assets,payloads,preflights,result,rows=[],hiddenFrames=0,frame=0,playing=false,lastTime=0,elapsed=0,token=0;
  const meshCache=new Map();
  const wheels=[];
  function clear(group){while(group.children.length){const child=group.children[0];group.remove(child);child.traverse(node=>{node.geometry?.dispose();if(Array.isArray(node.material))node.material.forEach(material=>material.dispose());else node.material?.dispose()})}}
  function box(group,size,position,color){const mesh=new THREE.Mesh(new THREE.BoxGeometry(...size),new THREE.MeshStandardMaterial({color,roughness:.75}));mesh.position.fromArray(position);group.add(mesh);return mesh}
  async function json(url,expected){
    const response=await fetch(url);if(!response.ok)throw Error(`Missing recorded artifact (${response.status}): ${url.pathname}`);
    const bytes=await response.arrayBuffer();
    return decodeRecordedJSON(bytes,expected,url.pathname.endsWith('.json.gz'));
  }

  function output(name){const hash=manifest.outputs.find(artifact=>artifact.path===name)?.sha256;if(!hash)throw Error('Unmanifested result: '+name);return json(new URL(name,base),hash)}
  function stop(){playing=false;elapsed=0;el('play').textContent='Play'}
  function poseAt(row){return {position_m:row.position_m,quaternion_wxyz:row.quaternion_wxyz}}
  function lensView(row){
    if(!row?.camera_pose){el('follow').value='chassis';orbit.enabled=true;return}
    const pose=row.camera_pose,direction=new THREE.Vector3(...pose.direction_world);camera.near=.0001;
    camera.position.fromArray(pose.position_m).addScaledVector(direction,.002);camera.up.fromArray(pose.up_world);
    camera.lookAt(camera.position.clone().add(direction));camera.updateProjectionMatrix();orbit.enabled=false;
  }
  function reset(){
    if(!rows.length){camera.position.set(-.45,-.6,.38);orbit.target.set(0,0,.08);camera.up.set(0,0,1);orbit.update();return}
    if(el('follow').value==='lens'){lensView(rows[frame]);return}
    const row=rows[frame],position=new THREE.Vector3(...row.position_m),offset=new THREE.Vector3(-.45,-.6,.38),up=new THREE.Vector3(0,0,1);
    if(el('follow').value==='chassis'){const [w,x,y,z]=row.quaternion_wxyz,rotation=new THREE.Quaternion(x,y,z,w);offset.applyQuaternion(rotation);up.applyQuaternion(rotation)}
    camera.position.copy(position).add(offset);camera.up.copy(up);camera.near=.001;camera.updateProjectionMatrix();orbit.target.copy(position);orbit.enabled=true;orbit.update();
  }
  function stats(row){
    const c=result.config,mass=result.compiled_mass_kg,fixed=(value,digits=3)=>Number.isFinite(value)?value.toFixed(digits):'unavailable';
    const outcome=result.execution_error?'RETAINED EXECUTION FAILURE':!result.modeled_geometry_gate_met?'GEOMETRY INVALID/UNKNOWN · conditional motion only':result.modeled_gate_met?'MODELED CRITERIA MET':'MODELED CRITERIA FAILED';
    const preflight=preflights[c.cad_case_id],check=value=>value===true?'passed':value===false?'failed':'unknown / not applicable';
    el('stats').textContent=`${c.panel} · ${c.mast_state} · ${c.profile}${mass===undefined?'':` · total ${fixed(mass)}kg`}\n${outcome}\nGrade ${c.slope_deg}° · cross slope ${c.side_slope_deg}° · obstacle ${(c.obstacle_m*1000).toFixed(0)}mm · μ${c.friction}\n`+
      (result.execution_error?`Failure: ${result.execution_error}\n`:'')+
      (result.distance_m===undefined?'':`Final travel ${fixed(result.distance_m)}m · coast rollback ${fixed(result.coast_rollback_m)}m · ground-XY drift ${fixed(result.ground_xy_drift_m===null?null:result.ground_xy_drift_m*1000,1)}mm\n`)+
      `CAD hard clearance: ${check(result.cad_hard_envelope_pass)} · CAD keepouts: ${check(result.cad_keepouts_pass)} · physical installation: unvalidated\n`+
      (preflight?`Full-stroke conservative wheel gap ${(preflight.continuous_stroke_gap_lower_bound_m*1000).toFixed(2)}mm · full payload contacts enabled\n`:'Unladen baseline · no added payload geometry\n')+
      (c.obstacle_m&&result.all_wheel_bounds_beyond_block!==undefined?`All trailing wheel bounds beyond obstacle: ${result.all_wheel_bounds_beyond_block?'yes':'no'}\n`:'')+
      (row?`Recorded ${row.t_s.toFixed(2)}s · speed ${fixed(row.speed_m_s)}m/s · payload contact pairs ${row.payload_contact_count}\nSuspension [mm]: ${row.suspension_m.map(value=>(value*1000).toFixed(2)).join(', ')}`:'No recorded trajectory available for this case.')+(hiddenFrames?`\n${hiddenFrames} invalid/time-reset raw frames retained in evidence and excluded from rendering.`:'');
  }
  function setFrame(next){
    if(!rows.length)return;
    const previous=rows[frame];frame=Math.max(0,Math.min(rows.length-1,next));const row=rows[frame];
    if(el('follow').value==='chassis'&&previous)followRecordedPose(camera,orbit,poseAt(previous),poseAt(row));
    applyRecordedPose(rover,poseAt(row));row.wheel_poses.forEach((pose,index)=>applyRecordedPose(wheels[index],pose));
    if(el('follow').value==='lens')lensView(row);
    el('seek').value=frame;el('time').textContent=row.t_s.toFixed(2)+'s';stats(row);
  }
  async function nativeAssembly(variant,currentToken){
    const key=variant.mesh_path,expected=manifest.inputs[key];if(!expected)throw Error('Native mesh not pinned in execution inputs');
    let data=meshCache.get(key);if(!data){data=await fetchSolarMesh(key,expected);meshCache.set(key,data)}
    if(currentToken!==token)return;
    for(const object of data.objects){
      const vertices=object.vertices.flatMap(vertex=>cadPoint(vertex,assets.chassis_origin_in_cad_mm));
      const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(vertices,3));geometry.setIndex(object.triangles.flat());geometry.computeVertexNormals();
      let color=object.name.includes('pv-panel')?'#1c416c':object.name.includes('camera-frame')?'#222b2c':object.name.includes('camera')?'#3e6552':object.name.includes('antenna')?'#c4c8bd':object.name.includes('lead')||object.name.includes('harness')?'#ba7040':object.representation.includes('printed')?'#c5ad77':'#728b73';
      const mesh=new THREE.Mesh(geometry,new THREE.MeshStandardMaterial({color,roughness:.7,side:THREE.DoubleSide}));mesh.name=object.name;rover.add(mesh);
    }
  }
  async function loadCase(index){
    const currentToken=++token;stop();result=summary[index];rows=[];hiddenFrames=0;frame=0;el('stats').textContent='Loading selected recorded condition…';el('play').disabled=true;el('seek').disabled=true;
    clear(terrain);clear(rover);clear(wheelGroup);wheels.length=0;rover.visible=false;wheelGroup.visible=false;
    const c=result.config;
    if(result.terrain_quaternion_wxyz){const [w,x,y,z]=result.terrain_quaternion_wxyz;terrain.quaternion.set(x,y,z,w)}else terrain.quaternion.identity();
    box(terrain,[20,20,.004],[0,0,-.002],'#b5c4ac');
    replaceRecordedObstacle(obstacleWorld,result.obstacle_pose||null);
    box(rover,[.17,.086,.036],[0,0,0],'#255b50');
    for(let i=0;i<4;i++){
      const wheel=new THREE.Group(),tire=new THREE.Mesh(new THREE.CylinderGeometry(.03,.03,.02,28),new THREE.MeshStandardMaterial({color:'#25302c',roughness:1}));wheel.add(tire);
      box(wheel,[.048,.021,.005],[0,0,0],'#a9b9a3');wheelGroup.add(wheel);wheels.push(wheel);
    }
    const variant=assets.variants.find(item=>item.id===c.cad_case_id);
    const traceEntry=manifest.traces.find(entry=>entry.case_name===c.name);
    if(!traceEntry||traceEntry.path!==c.trace_path||traceEntry.sha256!==manifest.outputs.find(entry=>entry.path===c.trace_path)?.sha256)throw Error('Missing/inconsistent compressed trace mapping');
    el('trace-download').href=new URL(traceEntry.path,base);el('trace-download').hidden=false;
    let downloads=el('native-downloads');if(!downloads){downloads=document.createElement('p');downloads.id='native-downloads';el('trace-download').parentElement.after(downloads)}
    downloads.replaceChildren();if(variant){for(const [file,label] of [['assembly-meshes.json.gz','Native mesh JSON (.gz)'],['assembly.glb.gz','Native GLB (.gz)'],['assembly.step.gz','Native STEP (.gz)']]){const link=document.createElement('a');link.href=new URL('../../'+variant.mesh_path.replace('assembly-meshes.json',file),import.meta.url);link.textContent=label;link.download='';downloads.append(link,document.createTextNode(' · '))}}
    const jobs=[output(traceEntry.path)];if(variant)jobs.push(nativeAssembly(variant,currentToken));
    const [trace]=await Promise.all(jobs);if(currentToken!==token)return;rows=[];
    for(const row of trace){if(!isFiniteRecordedPose(row)||(rows.length&&row.t_s<=rows.at(-1).t_s))break;rows.push(row)}
    hiddenFrames=trace.length-rows.length;
    if(!rows.length){stats(null);reset();return}
    if(!rows.every(row=>row.wheel_poses?.length===4))throw Error('Recorded direct wheel poses missing');
    rover.visible=true;wheelGroup.visible=true;el('seek').max=rows.length-1;el('seek').disabled=false;el('play').disabled=false;setFrame(0);reset();
  }
  function options(){
    const panel=el('panel').value;el('mast').disabled=panel==='none';el('profile').disabled=panel==='none';
    const choices=summary.map((result,index)=>({result,index})).filter(({result})=>result.config.panel===panel&&(panel==='none'||(result.config.mast_state===el('mast').value&&result.config.profile===el('profile').value)));
    el('case').replaceChildren();let selected;
    for(const group of ['grade','obstacle','combined','cross_slope']){
      const optgroup=document.createElement('optgroup');optgroup.label=group.replace('_',' ');
      for(const {result,index} of choices.filter(item=>item.result.config.group===group)){
        const c=result.config;optgroup.append(new Option(`${c.slope_deg}° grade · ${c.side_slope_deg}° cross · ${(c.obstacle_m*1000).toFixed(0)}mm block · μ${c.friction}${result.execution_error?' · execution error':''}`,index));
        if(selected===undefined||c.group==='grade'&&c.slope_deg===20&&c.friction===.6)selected=index;
      }
      if(optgroup.children.length)el('case').append(optgroup);
    }
    if(selected!==undefined){el('case').value=selected;loadCase(selected).catch(failure)}
  }
  function failure(error){stop();el('status').textContent='Recorded artifact could not be verified. '+error.message;el('play').disabled=true;el('seek').disabled=true;rover.visible=false;wheelGroup.visible=false}
  el('case').onchange=()=>loadCase(Number(el('case').value)).catch(failure);
  for(const id of ['panel','mast','profile'])el(id).onchange=options;
  el('play').onclick=()=>{if(!rows.length)return;if(frame===rows.length-1)setFrame(0);playing=!playing;elapsed=0;el('play').textContent=playing?'Pause':'Play'};
  el('seek').oninput=()=>{stop();setFrame(Number(el('seek').value))};el('reset').onclick=reset;el('follow').onchange=reset;
  new ResizeObserver(()=>{const rect=el('view').getBoundingClientRect();renderer.setSize(rect.width,rect.height);camera.aspect=rect.width/rect.height;camera.updateProjectionMatrix()}).observe(el('view'));
  reset();
  function animate(now){
    requestAnimationFrame(animate);
    if(playing&&rows.length){elapsed+=(now-lastTime)*Number(el('speed').value)/1000;while(frame<rows.length-1&&elapsed>=rows[frame+1].t_s-rows[frame].t_s){elapsed-=rows[frame+1].t_s-rows[frame].t_s;setFrame(frame+1)}if(frame===rows.length-1)stop()}
    lastTime=now;if(el('follow').value!=='lens')orbit.update();renderer.render(scene,camera);
  }
  requestAnimationFrame(animate);
  try{
    manifest=await json(new URL('run-manifest.json',base));const status=await output('run-status.json');
    if(status.state!=='completed'||manifest.stage_id!=='solar-routed-dynamics-029')throw Error('Study has no completed execution manifest');
    [summary,payloads,assets,preflights]=await Promise.all(['summary.json','payloads.json','replay-assets.json','wheel-clearance-preflight.json'].map(output));
    if(summary.length!==manifest.case_count)throw Error('Recorded case inventory mismatch');
    el('status').textContent=`${summary.length} retained cases · MuJoCo ${manifest.runtime.mujoco} · native CAD payloads · recorded replay only`;
    el('source').textContent=`Executed ${manifest.executed_at}. Source ${manifest.source_commit}. CAD manifest SHA-256 ${manifest.cad_manifest_sha256}. Selected traces, mesh inputs and result JSON are checked against the execution manifest before display.`;
    options();
  }catch(error){failure(error)}
}

if(typeof document!=='undefined'&&document.getElementById('view'))main().catch(error=>{const status=document.getElementById('status');if(status)status.textContent='Replay unavailable: '+error.message});
