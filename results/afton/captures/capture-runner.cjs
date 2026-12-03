const {chromium}=require('/private/tmp/afton-browser/node_modules/playwright');
const fs=require('fs'),path=require('path'),crypto=require('crypto'),assert=require('assert');
const root='/private/tmp/crawler-network-qa/autonomous-crawler-lab';
const dest=path.join(root,'results/afton/captures');fs.mkdirSync(dest,{recursive:true});
const repository='https://github.com/pwdel/autonomous-crawler-lab',commit='9e0f53192119d2844959c702a6245ba31956e42b';
let output={schema_version:1,source:{repository,commit},runtime:{playwright:require('/private/tmp/afton-browser/node_modules/playwright/package.json').version},captures:[],checks:[],console_errors:[],warnings:[],failed_requests:[]};
if(process.env.RESUME_CAPTURE==='mission'){output=JSON.parse(fs.readFileSync(path.join(dest,'capture-manifest.json'),'utf8'));delete output.failure;}
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const save=()=>fs.writeFileSync(path.join(dest,'capture-manifest.json'),JSON.stringify(output,null,2)+'\n');
let browser;
function record(name,details){output.checks.push({name,passed:true,details,checked_at:new Date().toISOString()});console.log('PASS',name,details||'');save()}
async function capture(page,name,source,context,options={}){
 const captured_at=new Date().toISOString(),filename=name+(name.endsWith('.jpg')?'':'.png'),file=path.join(dest,filename);
 const bytes=await page.screenshot({path:file,fullPage:false,...options});
 const entry={path:'results/afton/captures/'+filename,sha256:sha(bytes),captured_at,source:{repository,commit,path:'web/afton/'+source+'.html'},url:page.url(),viewport:page.viewportSize(),method:'browser-screenshot',tool:{name:'Playwright Chromium',version:output.runtime.chromium,playwright_version:output.runtime.playwright},context};
 output.captures.push(entry);save();console.log('CAPTURE',filename,entry.sha256);
}
async function range(page,selector,value){await page.locator(selector).evaluate((el,v)=>{el.value=String(v);el.dispatchEvent(new Event('input',{bubbles:true}))},value)}
async function loadedPhotos(page){await page.waitForFunction(()=>[...document.querySelectorAll('img[data-variant]')].every(image=>image.complete&&image.naturalWidth>0&&image.closest('.photo-shell').dataset.state==='ready'))}
async function open(context,name,query=''){
 const page=await context.newPage();
 page.on('console',msg=>{if(msg.type()==='error')output.console_errors.push({page:name,text:msg.text()});else if(msg.type()==='warning')output.warnings.push({page:name,text:msg.text()})});
 page.on('pageerror',error=>output.console_errors.push({page:name,text:String(error)}));
 page.on('requestfailed',request=>output.failed_requests.push({page:name,url:request.url(),failure:request.failure()}));
 await page.goto(`http://127.0.0.1:8872/web/afton/${name}.html${query}`,{waitUntil:'domcontentloaded',timeout:90000});return page;
}
async function photos(context,name){
 const page=await open(context,name,'?frame=61');await loadedPhotos(page);
 assert.match(await page.locator('[data-frame-label]').first().textContent(),/Frame 62 \/ 122/);
 await page.locator('#next').click();await loadedPhotos(page);assert.equal(await page.locator('#seek').inputValue(),'62');
 await range(page,'#seek',0);await loadedPhotos(page);assert((await page.locator('img[data-variant]').first().getAttribute('src')).includes('395156489439573'));
 await range(page,'#seek',121);await loadedPhotos(page);assert((await page.locator('img[data-variant]').first().getAttribute('src')).includes('158824346750002'));
 await range(page,'#seek',61);await loadedPhotos(page);await page.selectOption('#speed','4');await page.locator('#play').click();await page.waitForFunction(()=>Number(document.querySelector('#seek').value)>61);await page.locator('#play').click();
 await range(page,'#seek',61);await loadedPhotos(page);
 const images=await page.locator('img[data-variant]').evaluateAll(els=>els.map(e=>({variant:e.dataset.variant,src:e.currentSrc,width:e.naturalWidth,height:e.naturalHeight})));
 if(name==='camera')assert.deepEqual(images.map(i=>[i.width,i.height]),[[1024,768],[640,480],[320,240]]);
 record(`${name}: seek, first/last, next, timed playback, loaded variants`,images);
 await page.evaluate(()=>window.scrollTo(0,0));await capture(page,`${name}-desktop`,name,'Actual committed source-image viewer. Selected zero-based frame61 (photo62/122,122s). Next, endpoints, seek and timed playback operated; paused after returning to frame61. All displayed variants loaded with their natural dimensions. No new reconstruction or field execution.');
 await capture(page,`${name}-fullpage`,name,'Full-page screenshot of the same inspected source-image viewer, paused at zero-based frame61.',{fullPage:true});await page.close();
}
async function terrain(context){
 const page=await open(context,'terrain');await page.waitForFunction(()=>!document.querySelector('#station').disabled);
 const start=await page.locator('#station-elevation').textContent();await range(page,'#station',120);assert.notEqual(await page.locator('#station-elevation').textContent(),start);
 await page.locator('#steepest').click();const steep=await page.locator('#station-grade').textContent();await page.locator('#show-gps').uncheck();await page.locator('#show-gps').check();await range(page,'#station',120);
 record('terrain: station seek, steepest selection and raw GPS toggle',{station:await page.locator('#station-distance').textContent(),grade:await page.locator('#station-grade').textContent(),steepest_grade:steep,query_note:'Viewer does not implement station query parameters; selection made via actual range input.'});
 await capture(page,'terrain-desktop','terrain','Actual committed DEM/profile viewer after selecting station index120 via its range input. Steepest-window control and raw GPS overlay toggle operated. The viewer has no station query parameter; selected state is recorded here. This screenshot displays existing GIS analysis, not a new survey.');
 await capture(page,'terrain-fullpage','terrain','Full-page screenshot of the same inspected terrain viewer at station index120.',{fullPage:true});await page.close();
}
async function reconstruction(context){
 const page=await open(context,'reconstruction');await page.waitForFunction(()=>!document.querySelector('#component').disabled);
 await page.selectOption('#component','1');await page.waitForFunction(()=>document.querySelector('#component-cameras').textContent==='4');assert.equal(await page.locator('#component-points').textContent(),'78');
 await page.selectOption('#camera-select','1');await page.locator('#show-cameras').uncheck();await page.locator('#show-cameras').check();await page.selectOption('#point-color','error');await range(page,'#point-size',6);
 const box=await page.locator('#sfm-viewer canvas').boundingBox(),before=sha(await page.locator('#sfm-viewer canvas').screenshot());
 await page.mouse.move(box.x+box.width*.5,box.y+box.height*.5);await page.mouse.down();await page.mouse.move(box.x+box.width*.67,box.y+box.height*.58,{steps:12});await page.mouse.up();
 await page.waitForFunction(()=>document.querySelector('#sfm-viewer canvas').width>0);const after=sha(await page.locator('#sfm-viewer canvas').screenshot());assert.notEqual(before,after);
 record('reconstruction: component1, recovered camera, frusta, point controls and orbit',{cameras:4,points:78,orbit_changes_canvas:true,camera:await page.locator('#camera-details').textContent()});
 await page.evaluate(()=>window.scrollTo(0,0));await capture(page,'reconstruction-desktop','reconstruction','Actual recorded sparse COLMAP component1:4 recovered source cameras and78 sparse points, independent arbitrary units. Orbit drag, camera selection, frusta toggle, point size and reprojection-error color controls operated. This rerenders recorded fragments; it does not execute COLMAP.');
 await capture(page,'reconstruction-fullpage','reconstruction','Full-page screenshot of the same inspected component1 viewer and retained trial outcomes.',{fullPage:true});await page.close();
}
async function mission(context){
 const page=await open(context,'mission','?frame=375');await page.waitForFunction(()=>window.aftonMission?.index===375,{timeout:90000});await page.waitForFunction(()=>document.querySelector('#source-photo').complete&&document.querySelector('#source-photo').naturalWidth>0);
 const initial=await page.evaluate(()=>window.aftonMission);await range(page,'#seek',0);await page.waitForFunction(()=>window.aftonMission.index===0);await range(page,'#seek',750);await page.waitForFunction(()=>window.aftonMission.index===750);await range(page,'#seek',375);
 await page.selectOption('#speed','60');await page.locator('#play').click();await page.waitForFunction(()=>window.aftonMission.index>375);await page.locator('#play').click();const advanced=await page.evaluate(()=>window.aftonMission.index);await range(page,'#seek',375);
 await page.locator('#overview').click();const overview=sha(await page.locator('#view canvas').screenshot());await page.locator('#locate').click();const follow=sha(await page.locator('#view canvas').screenshot());assert.notEqual(overview,follow);
 await page.locator('details summary').click();await page.locator('#photos-toggle').check();const corridor=sha(await page.locator('#view canvas').screenshot());await page.locator('#photos-toggle').uncheck();const noCorridor=sha(await page.locator('#view canvas').screenshot());
 // Inspect the unmodified animation closure through Chromium's debugger.
 const cdp=await context.newCDPSession(page);await cdp.send('Debugger.enable');
 const paused=new Promise(resolve=>cdp.once('Debugger.paused',resolve));
 const breakpoint=await cdp.send('Debugger.setBreakpointByUrl',{url:'http://127.0.0.1:8872/web/afton/mission.js',lineNumber:36,columnNumber:0});
 const pause=await paused;
 const inspected=await cdp.send('Debugger.evaluateOnCallFrame',{callFrameId:pause.callFrames[0].callFrameId,expression:`JSON.stringify((()=>{const hidden=[];scene.traverse(o=>{if(o.isMesh&&o.layers.mask===4)hidden.push({mask:o.layers.mask,visibleToCamera:o.layers.test(lens.layers)})});return {canvasParent:'lens',position:lens.position.toArray(),forward:lens.getWorldDirection(new THREE.Vector3()).toArray(),up:lens.up.toArray(),layers:lens.layers.mask,hidden_camera_parts:hidden,near:lens.near,far:lens.far}})())`,returnByValue:true});
 await cdp.send('Debugger.removeBreakpoint',{breakpointId:breakpoint.breakpointId});await cdp.send('Debugger.resume');await cdp.detach();
 if(inspected.exceptionDetails)throw new Error('Lens inspection: '+JSON.stringify(inspected.exceptionDetails));
 const lens=JSON.parse(inspected.result.value),rendering=[lens];
 const row=await page.evaluate(()=>window.aftonMission.row),epsilon=1e-8;
 assert(lens.position.every((v,i)=>Math.abs(v-row.camera_position_m[i])<epsilon));assert(lens.forward.every((v,i)=>Math.abs(v-row.camera_direction[i])<epsilon));assert(lens.up.every((v,i)=>Math.abs(v-row.camera_up[i])<epsilon));assert(lens.hidden_camera_parts.length>=2&&lens.hidden_camera_parts.every(p=>!p.visibleToCamera));
 record('mission: endpoints, seek, Play advances, whole-route/follow, corridor and exact lens transform',{initial_frame:initial.index,advanced_to:advanced,overview_follow_differ:true,corridor_changes_canvas:corridor!==noCorridor,rendering_observations:rendering,position_direction_up_match_exported_row:true,camera_proxy_hidden_from_lens:true});
 await page.locator('details summary').click();await page.evaluate(()=>window.scrollTo(0,0));await capture(page,'mission-desktop','mission','Actual recorded ideal kinematic mission replay at zero-based frame375. Endpoints, Play, seek, whole-route/follow and photographic-corridor controls operated. Lens position, direction and up matched the exported row within1e-8; camera-body/lens proxies are excluded from lens-camera layers. Source photo separately loaded. No new dynamics, navigation or field execution.');
 await page.locator('.mission-layout').scrollIntoViewIfNeeded();await page.evaluate(()=>window.scrollTo(0,document.querySelector('.mission-layout').getBoundingClientRect().top+window.scrollY-8));
 await capture(page,'mission-preview.jpg','mission','Actual scrolled browser viewport starting at the mission canvas section. Paused at frame375 in follow view; third-person CAD rover, modeled DEM lens view and separately attributed source photo visible. Native browser JPEG screenshot; no post-capture image edits.',{type:'jpeg',quality:90});
 await page.evaluate(()=>window.scrollTo(0,0));await capture(page,'mission-fullpage','mission','Full-page screenshot of the same inspected ideal kinematic replay at frame375.',{fullPage:true});
 await page.close();
}
async function mobile(){
 const context=await browser.newContext({viewport:{width:390,height:844},deviceScaleFactor:1,isMobile:true,hasTouch:true});
 let page=await open(context,'route','?frame=61');await loadedPhotos(page);await page.locator('#next').click();await loadedPhotos(page);await range(page,'#seek',61);await loadedPhotos(page);await page.evaluate(()=>window.scrollTo(0,0));
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);assert(!overflow);
 await capture(page,'route-mobile','route','Actual390×844 mobile-emulated Chromium viewport. Source frame61; Next and seek operated, photo loaded, no horizontal overflow. Source-image replay, not a mobile field capture.',{fullPage:true});await page.close();
 page=await open(context,'mission','?frame=375');await page.waitForFunction(()=>window.aftonMission?.index===375,{timeout:90000});await page.waitForFunction(()=>document.querySelector('#source-photo').complete&&document.querySelector('#source-photo').naturalWidth>0);await page.locator('#locate').click();assert(!(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)));
 await capture(page,'mission-mobile','mission','Actual390×844 mobile-emulated Chromium full-page screenshot at frame375, follow view. Both WebGL canvases and source photo loaded; no horizontal overflow. Recorded ideal kinematic replay.',{fullPage:true});
 await page.evaluate(()=>window.scrollTo(0,document.querySelector('#view').getBoundingClientRect().top+window.scrollY-8));await capture(page,'mission-mobile-viewport','mission','Actual scrolled390×844 mobile-emulated viewport at the third-person mission canvas, paused frame375. Native browser screenshot.');
 record('mobile: route and mission responsive rendering',{viewport:{width:390,height:844},route_horizontal_overflow:false,mission_horizontal_overflow:false});await context.close();
}
(async()=>{try{
 browser=await chromium.launch({headless:true,args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});output.runtime.chromium=browser.version();output.runtime.browser_arguments=['--use-angle=swiftshader','--enable-unsafe-swiftshader'];save();console.log('BROWSER',output.runtime.chromium);
 const context=await browser.newContext({viewport:{width:1440,height:1100},deviceScaleFactor:1});context.setDefaultTimeout(90000);
 if(process.env.RESUME_CAPTURE!=='mission'){await photos(context,'route');await photos(context,'camera');await terrain(context);await reconstruction(context);}await mission(context);await context.close();await mobile();
 output.completed_at=new Date().toISOString();save();console.log('COMPLETE',output.captures.length,'screenshots',output.console_errors.length,'console errors');
}catch(error){output.failure={message:error.message,stack:error.stack,at:new Date().toISOString()};save();console.error(error);process.exitCode=1;}finally{if(browser)await browser.close()}})();
