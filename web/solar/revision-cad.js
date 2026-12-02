import * as THREE from 'three';
import {OrbitControls} from './vendor/OrbitControls.js';
import {fetchSolarMesh} from './revision-dynamics.js?v=lossless-transport-20261202';

const $=id=>document.getElementById(id);
if(new URLSearchParams(location.search).get('compact')==='1')document.body.classList.add('compact');
const host=$('cad-viewer'),status=$('cad-status');
const scene=new THREE.Scene();scene.background=new THREE.Color('#e9eee9');
const camera=new THREE.PerspectiveCamera(40,1,.0001,20);camera.up.set(0,0,1);
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,2));host.appendChild(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.autoRotateSpeed=.7;
scene.add(new THREE.HemisphereLight(0xffffff,0x627765,2.5));
const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(.3,-.4,.7);scene.add(light);
const assembly=new THREE.Group(),zones=new THREE.Group();scene.add(assembly,zones);
let bounds=new THREE.Box3(),generation=0,report=null,selected=null,outline=null;
const colors={base:'#93a9a0',lid:'#c4d1c7',tray:'#a6b5c4',pi:'#2c7a50',esp32:'#294e5f',gnss:'#b55e43',carrier:'#ad8b42',battery:'#495464',charger:'#bd8d38',bms:'#37887c','compute-reserve-bank':'#5b657e','compute-reserve':'#576d3e','gnss-antenna-housing':'#333e40','gnss-coax-coil':'#4d5758',camera:'#253a3a','pv-panel':'#284880','pv-panel-body':'#284880','pv-factory-lead':'#c45430','pv-extension-harness':'#d07a32','camera-cable':'#bf9f53','gnss-coax':'#39473d','camera-frame-left':'#27352f','camera-frame-right':'#27352f','camera-frame-crossbar':'#27352f','camera-body':'#263d35','camera-lens':'#182322','gnss-antenna':'#4d5850'};
const fmt=(v,n=1)=>Number(v).toFixed(n);
const vector=(values,n=1)=>values.map(v=>fmt(v,n)).join(', ');
const historical=new URLSearchParams(location.search).get('revision')==='023';
const resultRoot=new URL(historical?'../../results/solar-service-revision/':'../../results/solar-routed-clearance/',import.meta.url);
document.querySelector('.eyebrow').textContent=historical?'Retained first routing attempt · experiment023 · failed clearance':'Routed native model evidence · experiment028';

function dispose(group){for(const mesh of group.children){mesh.geometry?.dispose();if(Array.isArray(mesh.material))mesh.material.forEach(m=>m.dispose());else mesh.material?.dispose();}group.clear();}
function clearOutline(){if(outline){scene.remove(outline);outline.geometry.dispose();outline.material.dispose();outline=null;}}
function visible(){for(const mesh of assembly.children){mesh.visible=mesh.name==='pv-panel-body'?$('cad-panel').checked:mesh.name==='lid'?$('cad-lid').checked:mesh.name==='tray'?$('cad-tray').checked:mesh.userData.proxy?$('cad-proxies').checked:true;}zones.visible=$('cad-keepouts').checked;}
function explode(){const amount=Number($('cad-explode').value)/100;for(const mesh of assembly.children){mesh.position.copy(mesh.userData.explode).multiplyScalar(amount);}outline?.update();}
function reset(){const center=bounds.getCenter(new THREE.Vector3()),size=bounds.getSize(new THREE.Vector3()),r=Math.max(size.x,size.y,size.z);controls.target.copy(center);camera.position.copy(center).add(new THREE.Vector3(r*.9,-r*1.35,r*1.05));camera.lookAt(center);controls.update();}
function inspect(name){selected=assembly.children.find(mesh=>mesh.name===name)||null;clearOutline();$('cad-object').value=name;if(!selected)return;
  outline=new THREE.BoxHelper(selected,0xd8832f);scene.add(outline);
  const row=selected.userData.source,mass=report.mass_properties.entries.find(e=>e.name===name);
  const items=[['Part',name],['Geometry',row.representation],['Envelope mm',vector(row.bounds_mm.size)],['CAD min mm',vector(row.bounds_mm.min)],['Nominal mass',mass?fmt(mass.mass_g,2)+' g':'—'],['High mass',mass?fmt(mass.mass_high_g,2)+' g':'—'],['Inventory',mass?.inventory_ids?.join(', ')||mass?.basis||'Derived solid or route; see component ledger']];
  $('cad-inspector').replaceChildren();for(const [term,value] of items){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=term;dd.textContent=value;$('cad-inspector').append(dt,dd);}
}
async function load(){const gen=++generation,id=$('cad-case').value,prefix=new URL(id+'/',resultRoot);status.textContent='Loading executed native tessellation…';
  for(const [element,file] of [['cad-step','assembly.step.gz'],['cad-glb','assembly.glb.gz'],['cad-mesh','assembly-meshes.json.gz']]){$(element).href=new URL(file,prefix);$(element).download='';}
  try{const original='results/'+(historical?'solar-service-revision':'solar-routed-clearance')+'/'+id+'/assembly-meshes.json';const names=['export-coordinates.json','report.json','payload-for-physics.json'];const metadata=names.map(async name=>{const response=await fetch(new URL(name,prefix));if(!response.ok)throw Error('An executed CAD artifact is unavailable');return response.json()});const [data,meta,loadedReport,payload]=await Promise.all([fetchSolarMesh(original),...metadata]);if(gen!==generation)return;
    report=loadedReport;clearOutline();dispose(assembly);dispose(zones);$('cad-object').replaceChildren();$('cad-explode').value='0';
    for(const row of data.objects){const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(row.vertices.flat().map(v=>v/1000),3));geometry.setIndex(row.triangles.flat());geometry.computeVertexNormals();const proxy=row.representation==='component-envelope-proxy';const material=new THREE.MeshStandardMaterial({color:colors[row.name]||(proxy?'#438365':'#97a9a0'),roughness:.7,metalness:.06,transparent:row.name==='base'||row.name==='lid',opacity:row.name==='base'?.5:row.name==='lid'?.65:1,side:THREE.DoubleSide});const mesh=new THREE.Mesh(geometry,material);mesh.name=row.name;mesh.userData={proxy,source:row};assembly.add(mesh);const option=document.createElement('option');option.value=row.name;option.textContent=row.name;$('cad-object').append(option);}
    for(const box of meta.keepout_boxes_mm||[]){const geo=new THREE.BoxGeometry(...box.size.map(v=>v/1000));const lines=new THREE.LineSegments(new THREE.EdgesGeometry(geo),new THREE.LineBasicMaterial({color:'#bd7b18'}));lines.position.set(...box.min.map((v,i)=>(v+box.size[i]/2)/1000));lines.name=box.id;zones.add(lines);geo.dispose();}
    bounds.setFromObject(assembly);const center=bounds.getCenter(new THREE.Vector3());
    for(const mesh of assembly.children){const row=mesh.userData.source,mid=new THREE.Vector3(...row.bounds_mm.min.map((v,i)=>(v+row.bounds_mm.size[i]/2)/1000));const delta=mid.sub(center);delta.x*=.35;delta.y*=.35;delta.z=Math.max(.015,delta.z*.6);if(mesh.name==='lid')delta.z=.09;if(mesh.name==='tray')delta.z=.045;if(mesh.name==='base')delta.set(0,0,-.025);if(mesh.name==='pv-panel-body')delta.z=.14;mesh.userData.explode=delta;}
    const mass=report.mass_properties;$('cad-title').textContent=id.replaceAll('-',' ');$('cad-mass').textContent=fmt(mass.nominal_mass_g)+' g';$('cad-high').textContent=fmt(mass.conservative_mass_g)+' g high sensitivity · payload only';
    const failedContainment=(report.containment_checks||[]).filter(x=>!x.inside_with_margin).length,failedPairs=(report.component_pair_checks||[]).filter(x=>!x.pass).length,failedMaterial=(report.printed_material_checks||[]).filter(x=>!x.pass).length,failedZones=(report.keepout_checks||[]).filter(x=>!x.pass).length;
    $('cad-fit').textContent=`Hard envelope: ${report.hard_envelope_pass?'pass':'FAIL'}. Keepouts: ${report.represented_keepouts_pass?'pass':'FAIL'}. ${failedContainment} containment, ${failedPairs} component-pair, ${failedMaterial} reported material, ${failedZones} keepout failures. Installation remains unvalidated.`;
    $('cad-cg').textContent='Nominal CG in assumed chassis frame: ['+vector(payload.payload_com_chassis_m.map(v=>v*1000))+'] mm. Camera, route, fold and full suspension checks are retained in the report. No physical installation or branch-impact acceptance.';
    $('cad-mass-table').replaceChildren();for(const entry of mass.entries){const tr=document.createElement('tr'),name=document.createElement('td'),value=document.createElement('td');name.textContent=entry.name;value.textContent=fmt(entry.mass_g,2);tr.append(name,value);$('cad-mass-table').append(tr);}
    for(const [element,file] of [['cad-step','assembly.step.gz'],['cad-glb','assembly.glb.gz'],['cad-report','report.json'],['cad-physics','payload-for-physics.json'],['cad-dimensions','dimensions-top.svg']]){$(element).href=new URL(file,prefix).href;}
    $('cad-routes').textContent=JSON.stringify(report.routes||{},null,2);$('cad-ledger').href=new URL('component-ledger.csv',prefix);visible();explode();reset();inspect('pv-panel-body');status.textContent=`${data.objects.length} exported CAD objects · native panel source preserved · ${payload.collision_boxes.length} separate physics collision boxes. All checks and unresolved gates remain retained. Camera mount and wiring are design models.`;
  }catch(error){status.textContent='CAD viewer could not load: '+error.message+'. Serve the repository root over HTTP; artifact downloads remain available beside each result.';console.error(error);}
}
for(const id of ['cad-lid','cad-tray','cad-proxies','cad-keepouts','cad-panel'])$(id).addEventListener('change',visible);
$('cad-explode').addEventListener('input',explode);$('cad-reset').addEventListener('click',()=>{$('cad-explode').value='0';explode();reset();});$('cad-rotate').addEventListener('change',()=>{controls.autoRotate=$('cad-rotate').checked;});$('cad-case').addEventListener('change',load);$('cad-object').addEventListener('change',()=>inspect($('cad-object').value));
$('cad-cables').onclick=()=>{for(const id of ['cad-lid','cad-tray','cad-panel'])$(id).checked=false;visible();inspect('pv-factory-lead');};
$('cad-whole').onclick=()=>{for(const id of ['cad-lid','cad-tray','cad-panel','cad-proxies'])$(id).checked=true;$('cad-keepouts').checked=false;visible();reset();};
const raycaster=new THREE.Raycaster(),pointer=new THREE.Vector2();let press=null;
renderer.domElement.addEventListener('pointerdown',e=>{press=[e.clientX,e.clientY];});
renderer.domElement.addEventListener('pointerup',e=>{if(!press||Math.hypot(e.clientX-press[0],e.clientY-press[1])>5)return;const rect=renderer.domElement.getBoundingClientRect();pointer.set((e.clientX-rect.left)/rect.width*2-1,-(e.clientY-rect.top)/rect.height*2+1);raycaster.setFromCamera(pointer,camera);const hit=raycaster.intersectObjects(assembly.children.filter(m=>m.visible))[0];if(hit)inspect(hit.object.name);});
new ResizeObserver(()=>{const w=host.clientWidth,h=host.clientHeight;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix();}).observe(host);
function animate(){requestAnimationFrame(animate);controls.update();outline?.update();renderer.render(scene,camera);}animate();load();
