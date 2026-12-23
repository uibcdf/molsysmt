/** One scientific kernel, weak controller observation, real notebook and popups. */
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {dirname,resolve} from 'node:path';
import {sampleRetirementMemory} from './jupyter_memory_sampling.mjs';
import {activeControllerSnapshot,observeCellExecutions,receiveCellMarker,receivingText} from './jupyter_cell_receiving.mjs';
import {installNativeLifetimeObservation,registerNativeSnapshot,receiveNativeDisposal,inspectNativeLifetimes,assertNativeRetirement,retireObservedRows} from './prolonged_native_lifetimes.mjs';
const config=JSON.parse(await readFile(process.env.MOLSYSVIEWER_JUPYTER_SETTINGS,'utf8'));
const output=dirname(resolve(process.env.MOLSYSVIEWER_JUPYTER_SETTINGS));
const notebook=JSON.parse(await readFile(output+'/notebooks/system.ipynb','utf8'));
const secrets=[config.token];
const safeDiagnostic=value=>JSON.parse(JSON.stringify(value,(_,item)=>typeof item==='string'?receivingText(item,secrets).text:item));
const {chromium}=createRequire(config.viewer_root+'/molsysviewer/js/package.json')('playwright');
const cycles=Number(process.env.MSV_LONG_CYCLES??30),activeSeconds=Number(process.env.MSV_LONG_ACTIVE_SECONDS??30);
assert.ok(Number.isInteger(cycles)&&cycles>0&&cycles<=30&&activeSeconds>=.5&&activeSeconds<=90);
let browser,page,cdp,cellObserver,observationPage,stage='start';
let receiving={phase:'start',binding_stage:'not_started',expected_viewer_id:null};
const errors=[],baselineErrors=[],records=[],started=Date.now();
const cell=(i,p=page)=>p.locator('.jp-NotebookPanel:visible .jp-Cell').nth(i);
const surface=i=>cell(i).locator('[data-molsysviewer-canvas-output]').first();
async function execute(i,p=page){
 observationPage=p;
 const freshSurface=p===page&&[0,1,3].includes(i);
 receiving={...receiving,operation:stage,phase:'waiting_for_kernel_idle',cell_index:i,
  cell_id:notebook.cells[i]?.id,marker:null,marker_received:false,
  ...(freshSurface?{surface_kind:'notebook',expected_surface_cell_index:i,expected_viewer_id:null,binding_stage:'not_started'}:{})};
 await p.getByText(/Isolated molecular tools receiving\s*\|\s*Idle/).waitFor();
 if(p===page)cellObserver.arm(receiving.cell_id);
 receiving.phase='requesting_cell_execution';
 await cell(i,p).locator('.cm-content').click();await p.getByRole('button',{name:/Run this cell and advance/}).click();
 receiving.phase='cell_execution_requested';
}
async function marker(s){receiving.marker=s;await receiveCellMarker(page,cellObserver,receiving);}
async function canvasReady(i,viewerId){
 receiving={...receiving,phase:'waiting_for_canvas',surface_kind:'notebook',expected_surface_cell_index:i,
  expected_viewer_id:viewerId,binding_stage:'not_started'};
 await surface(i).locator('canvas').waitFor();receiving.phase='canvas_received';
}
async function controls(p,scope=p){
 observationPage=p;receiving.phase='opening_canvas_controls';
 await scope.getByRole('button',{name:'Show canvas controls',exact:true}).focus();
 await p.keyboard.press('Enter');
 // Enter initiates an asynchronous visibility/focus transfer. focus() on a
 // hidden descendant can silently leave the hotspot active. Receive the real
 // transfer in this canvas before the caller targets another button.
 await scope.locator('.molsysviewer-controls button:focus').waitFor({state:'visible'});
 receiving.phase='canvas_controls_received';
}
async function installObservation(p){
 await p.addInitScript(()=>{
  window.__longRefs=[];
  let runtime;
  Object.defineProperty(window,'__molsysviewer_anywidget_runtime__',{configurable:true,get:()=>runtime,set(value){
   runtime=value;const C=value?.module?.MolSysViewerController;if(!C||C.create.__longWrapped)return;
   const create=C.create;const wrapped=async function(...args){const c=await create.apply(this,args);window.__longRefs.push(new WeakRef(c));
    const original=c.trajectory.setTrajectoryFrame;c.trajectory.setTrajectoryFrame=function(...parameters){const trace=window.__longFrameTrace??=[];const row={viewer_id:c.initOptions?.model?.get('runtime_viewer_id'),requested:typeof parameters[0]==='number'?parameters[0]:parameters[0]?.index,before:c.trajectory.getTrajectoryState().currentFrame,at:performance.now()};trace.push(row);if(trace.length>4096)trace.shift();const result=original.apply(this,parameters);Promise.resolve(result).then(value=>{row.result=value;row.after=c.trajectory.getTrajectoryState().currentFrame;},error=>{row.error=error.name;});return result;};return c;};wrapped.__longWrapped=true;C.create=wrapped;
  }});
  const open=window.open.bind(window);
  window.open=(...args)=>{
   const win=open(...args);if(!win)return win;const append=win.Node.prototype.appendChild;
   win.Node.prototype.appendChild=function(node){
    if(node.tagName==='SCRIPT'&&node.textContent.includes('await boot(module)'))node.textContent=node.textContent.replace('await boot(module)',`const create=module.MolSysViewerController.create;module.MolSysViewerController.create=async function(...args){const c=await create.apply(this,args);window.__longRefs=[...(window.__longRefs||[]),new WeakRef(c)];return c;};await boot(module)`);
    return append.call(this,node);
   };return win;
  };
 });
}
async function bind(p,i,viewerId){
 observationPage=p;receiving={...receiving,phase:'waiting_for_controller_binding',
  surface_kind:p===page?'notebook':'popup',expected_surface_cell_index:p===page?i:null,
  expected_viewer_id:viewerId??receiving.expected_viewer_id,binding_stage:'waiting'};
 if(p===page){await surface(i).scrollIntoViewIfNeeded();const handle=await surface(i).elementHandle();try{const ready=await p.waitForFunction(({root,viewerId})=>{
  const c=(window.__longRefs??[]).map(r=>r.deref()).find(c=>c?.canvasHost?.isConnected&&root.contains(c.canvasHost)&&(!viewerId||c.initOptions?.model?.get('runtime_viewer_id')===viewerId));
  if(c){window.__longActive=c;return true;}return false;
 },{root:handle,viewerId});await ready.dispose();}finally{await handle.dispose();}}
 else {const ready=await p.waitForFunction(()=>{const c=(window.__longRefs??[]).map(r=>r.deref()).find(c=>c?.canvasHost?.isConnected);if(c){window.__longActive=c;return true;}return false;});await ready.dispose();}
 receiving.binding_stage='bound';receiving.phase='controller_bound';
}
async function frame(p,index){observationPage=p;receiving.phase='waiting_for_structure_index';receiving.expected_structure_index=index;await p.waitForFunction(index=>window.__longActive?.trajectory.getTrajectoryState().currentFrame===index,index);receiving.phase='structure_index_received';}
const recordPage=p=>p.on('pageerror',e=>errors.push({stage,error:String(e),stack:e.stack}));
try{
 browser=await chromium.launch({headless:true,executablePath:config.chromium,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--enable-precise-memory-info','--js-flags=--expose-gc']});
 const plain=await browser.newPage();plain.on('pageerror',e=>baselineErrors.push({error:String(e),stack:e.stack}));await plain.goto(`http://127.0.0.1:${config.port}/lab/workspaces/long-plain-${Date.now()}/tree/plain.ipynb?token=${config.token}`,{waitUntil:'domcontentloaded'});await plain.locator('.jp-Cell').first().filter({hasText:'PLAIN_JUPYTER_CONTROL_OK'}).waitFor();await execute(0,plain);await plain.getByText('PLAIN_JUPYTER_CONTROL_OK 2',{exact:true}).waitFor();await plain.close();
 page=await browser.newPage({viewport:{width:1500,height:1200}});page.setDefaultTimeout(30000);recordPage(page);cellObserver=observeCellExecutions(page,{secrets});await installObservation(page);
 await installNativeLifetimeObservation(page);cdp=await page.context().newCDPSession(page);
 await page.goto(`http://127.0.0.1:${config.port}/lab/workspaces/long-${Date.now()}/tree/system.ipynb?token=${config.token}`,{waitUntil:'domcontentloaded'});await cell(0).filter({hasText:'import molsysviewer as msv'}).waitFor();const no=page.getByRole('button',{name:'No',exact:true});if(await no.isVisible())await no.click();await execute(0);await marker('LONG_SETUP_READY');receiving.phase='reading_witness_identity';const witnessId=JSON.parse(await readFile(output+'/witness-expected.json','utf8')).viewer_id;await canvasReady(0,witnessId);await bind(page,0,witnessId);
 const witnessInitialization=await page.evaluate(async()=>{
  const c=window.__longActive,canvas=c.plugin.canvas3d;const before=canvas.camera.getSnapshot(),initialAtoms=c.getStructureData()?.elementCount??0;
  const snapshot=await new Promise((resolve,reject)=>{let subscription,requested=false;const timer=setTimeout(()=>{subscription?.unsubscribe();reject(new Error('Witness did not complete its initial molecular framing'));},30000);
   subscription=canvas.didDraw.subscribe(()=>{if(!requested)return;const s=canvas.camera.getSnapshot(),radius=canvas.boundingSphere.radius*(canvas.props.sceneRadiusFactor??1);
    if(c.getStructureData()?.elementCount!==3983||canvas.camera.transition.inTransition||radius<=0||Math.abs(s.radiusMax-radius)/radius>=.1)return;
    clearTimeout(timer);subscription.unsubscribe();resolve(s);
   });requested=true;canvas.requestDraw();
  });
  window.__longWitness=c;const s=snapshot;window.__longWitnessCamera=JSON.stringify({position:s.position,target:s.target,up:s.up,fov:s.fov,mode:s.mode});delete window.__longActive;return {initial_atoms:initialAtoms,before,after:snapshot,criterion:'Actual completed native draw, 3983 loaded atoms, native initial-fit radius and no active camera transition'};
 });await writeFile(output+'/witness-initialization.json',JSON.stringify(witnessInitialization,null,2));
 await registerNativeSnapshot(page,{label:'witness',witness:true});
 for(let n=1;n<=cycles;n++){
  const cycleStart=Date.now(),cycleStages=[];const stamp=()=>{cycleStages.push({phase:stage,elapsed_ms:Date.now()-cycleStart});console.log('PHASE '+stage);};stage='cycle '+n+' load/edit/calculate';stamp();console.log('CYCLE '+n+' create');await execute(1);await marker('LONG_CREATED_'+n);receiving.phase='reading_created_identity';const expected=JSON.parse(await readFile(output+'/cycle-expected.json','utf8'));await canvasReady(1,expected.viewer_id);await bind(page,1,expected.viewer_id);await frame(page,4999);await page.waitForFunction(expected=>{
   const c=window.__longActive,s=c?.getStructureData();if(s?.elementCount!==expected.atoms)return false;const found={};for(const u of s.units)for(const a of u.elements){const k=u.model.atomicHierarchy.atomSourceIndex.value(a);if(Object.hasOwn(expected.positions,k))found[k]=Array.from(u.conformation.position(a,[0,0,0]));}
   return Object.entries(expected.positions).every(([k,v])=>found[k]?.every((x,i)=>x===Math.fround(v[i])));
  },expected);
  await registerNativeSnapshot(page,{label:`cycle-${n}-created`});
  stage='cycle '+n+' stale rejection and windows';stamp();await execute(2);await marker('LONG_WINDOWS_READY_'+n);await frame(page,0);await controls(page,surface(1));const opened=page.waitForEvent('popup');await surface(1).getByTitle('Open popup',{exact:true}).click();const canvas=await opened;recordPage(canvas);await canvas.locator('#molsysviewer-loading').waitFor({state:'hidden'});await bind(canvas);await frame(canvas,0);
  // Exercise the hidden-to-visible path instead of depending on the initial
  // two-second discovery window still being open on this particular cycle.
  await canvas.locator('canvas').focus();
  const bounds=await canvas.locator('canvas').boundingBox();assert.ok(bounds);
  await canvas.mouse.move(bounds.x+bounds.width*.75,bounds.y+bounds.height*.75);
  await canvas.waitForFunction(()=>{const s=document.querySelector('.molsysviewer-controls');return s?.inert&&getComputedStyle(s).visibility==='hidden';});
  await controls(canvas);const next=canvas.locator('[data-molsysviewer-trajectory-step="next"]');await next.focus();
  const nextFocused=await next.evaluate(element=>document.activeElement===element);
  assert.equal(nextFocused,true,'Next needs actual focus before keyboard activation');
  await canvas.keyboard.press('Enter');await frame(canvas,1);await frame(page,1);
  await controls(canvas);const toggle=canvas.getByTitle('Panel mode (N / W)',{exact:true});if(!await canvas.getByTitle('Popout panel to external window',{exact:true}).isVisible())await toggle.click();const detached=canvas.waitForEvent('popup');await canvas.getByTitle('Popout panel to external window',{exact:true}).click();const studio=await detached;recordPage(studio);await studio.locator('#molsysviewer-loading').waitFor({state:'detached'});await studio.close();await canvas.close();
  stage='cycle '+n+' coherent save/recovery';stamp();await execute(3);await marker('LONG_RECOVERED_'+n);receiving.phase='reading_recovered_identity';const recovered=JSON.parse(await readFile(output+'/cycle-recovered.json','utf8'));assert.equal(recovered.structure,1);await canvasReady(3,recovered.viewer_id);await bind(page,3,recovered.viewer_id);await frame(page,1);
  await registerNativeSnapshot(page,{label:`cycle-${n}-recovered`});

  await execute(4);await marker('LONG_PLAYING_'+n);await surface(3).scrollIntoViewIfNeeded();await bind(page,3,recovered.viewer_id);await page.waitForFunction(()=>window.__longActive.trajectory.getTrajectoryState().isPlaying);
  await page.evaluate(()=>{const c=window.__longActive,state={started:performance.now(),lastDraw:0,draws:0,frames:new Set()};let listening=false;state.subscription=c.plugin.canvas3d.didDraw.subscribe(()=>{if(!listening)return;state.lastDraw=performance.now();state.draws++;state.frames.add(c.trajectory.getTrajectoryState().currentFrame);});listening=true;window.__longPlayback=state;});stage='cycle '+n+' active playback';stamp();
  await page.waitForFunction(seconds=>{const s=window.__longPlayback;return s.lastDraw-s.started>=seconds*1000&&s.frames.size>=2&&window.__longActive.trajectory.getTrajectoryState().isPlaying;},activeSeconds,{timeout:(activeSeconds+30)*1000});
  const activity=await page.evaluate(()=>{const s=window.__longPlayback;s.subscription.unsubscribe();const row={seconds:(performance.now()-s.started)/1000,draws:s.draws,distinct_frames:s.frames.size};delete window.__longPlayback;return row;});
  stage='cycle '+n+' pause/final check';stamp();await execute(5);await marker('LONG_PAUSED_'+n);await frame(page,73);await execute(6);await marker('LONG_CLOSED_'+n);
  const diagnostic=await page.evaluate(()=>{const w=window.__longWitness,s=w.plugin.canvas3d.camera.getSnapshot();const camera=JSON.stringify({position:s.position,target:s.target,up:s.up,fov:s.fov,mode:s.mode});if(camera!==window.__longWitnessCamera)throw new Error('Independent witness camera changed '+JSON.stringify({before:JSON.parse(window.__longWitnessCamera),after:JSON.parse(camera)}));delete window.__longActive;globalThis.gc?.();window.__longRefs=window.__longRefs.filter(r=>r.deref());return {frame_trace:(window.__longFrameTrace??[]).slice(-200),gc_exposed:typeof globalThis.gc==='function',js_heap_bytes:performance.memory?.usedJSHeapSize??null,observed_controllers:window.__longRefs.length,controller_lifetimes:window.__longRefs.map(r=>{const c=r.deref();return {disposed:c?.disposed??null,connected:c?.canvasHost?.isConnected??false,atoms:c?.getStructureData()?.elementCount??null};}),connected_controllers:window.__longRefs.filter(r=>r.deref()?.canvasHost?.isConnected).length};});
  stage='cycle '+n+' native retirement sampling';stamp();await receiveNativeDisposal(page);
  const retirementMemory=await sampleRetirementMemory(page,cdp,{inspect:inspectNativeLifetimes});
  await writeFile(output+`/cycle-${n}-memory.json`,JSON.stringify(retirementMemory,null,2));
  assertNativeRetirement(retirementMemory,n);await retireObservedRows(page);
  const samplingOverhead=retirementMemory.after_collection.node_window_finished_ms-retirementMemory.raw.node_window_started_ms;
  records.push({cycle:n,stages:cycleStages,seconds:(Date.now()-cycleStart)/1000,activity,controls:{started_hidden:true,next_focused:nextFocused},legacy_memory_method:'same_evaluation_gc_performance_memory_and_weakrefs',retirement_memory:retirementMemory,sampling_overhead_ms:samplingOverhead,...diagnostic});await writeFile(output+'/browser-cycles.json',JSON.stringify(records,null,2));console.log('CYCLE '+n+' passed '+JSON.stringify({cycle:n,sampling_overhead_ms:samplingOverhead}));
 }
 stage='final cleanup';await execute(7);await marker('LONG_ALL_COMPLETE '+cycles);const native=JSON.parse(await readFile(output+'/long-ledger.json','utf8'));assert.equal(native.length,cycles);assert.equal(new Set(native.map(r=>r.kernel_identity)).size,1);assert.equal(new Set(native.map(r=>r.kernel_pid+':'+r.kernel_birth)).size,1);
 const fingerprint=e=>e.error+'|'+(e.stack?.split('\n')[1]||'');assert.ok(errors.every(e=>baselineErrors.some(b=>fingerprint(e)===fingerprint(b))));
 const blocks=[];for(let start=0;start<cycles;start+=10)blocks.push({first_cycle:start+1,last_cycle:Math.min(cycles,start+10),seconds:records.slice(start,start+10).reduce((sum,r)=>sum+r.seconds,0)});
 const result={cycles,active_seconds_per_cycle:activeSeconds,seconds:(Date.now()-started)/1000,blocks,records,native,frame_trace:await page.evaluate(()=>window.__longFrameTrace??[]),errors,baseline_errors:baselineErrors,scope:'One unchanged scientific Jupyter kernel, real '+(config.installed_pair ? 'installed' : 'source')+' APIs/widgets/Mol*, both popups, coherent session recovery and independent witness. Active playback is observed by native draws and changing structures, not idle waits. '+(config.installed_pair ? 'Automated installed receiving. See the matching kernel Conda and import receipts.' : 'Automated source receiving only.')};await writeFile(output+'/full-result.json',JSON.stringify(result,null,2));console.log(JSON.stringify({cycles,result:'passed',seconds:result.seconds,blocks}));
}catch(error){
 const snapshots=[];const windows=browser?browser.contexts().flatMap(c=>c.pages()):[];
 for(const [index,p] of windows.slice(0,8).entries()){
  const expected=p===observationPage?receiving:{phase:'other_window_at_failure',binding_stage:'not_started',expected_viewer_id:null,surface_kind:'unbound'};
  snapshots.push({window_index:index,observation:await activeControllerSnapshot(p,expected,{secrets}).catch(()=>({available:false,reason:'snapshot_failed'}))});
 }
 const native=await activeControllerSnapshot(observationPage,receiving,{secrets}).catch(()=>({available:false,reason:'snapshot_failed'}));
 const frameTrace=page&&!page.isClosed()?await page.evaluate(()=>(window.__longFrameTrace??[]).slice(-200)).catch(()=>null):null;
 const failure={schema:'molsysmt.prolonged_failure@2',stage,error:String(error),stack:error.stack,
  receiving,cell_failure:error.receiving??null,execution_observation:cellObserver?.snapshot()??null,
  records,errors:errors.slice(-32),frame_trace:frameTrace,native_observation:native,
  windows:snapshots,window_count:windows.length,windows_truncated:windows.length>8,
  diagnostics_scope:'Bounded execution/phase/controller evidence. No whole-notebook DOM or screenshot is collected; original successful cycle records remain in browser-cycles.json.'};
 await writeFile(output+'/full-failure.json',JSON.stringify(safeDiagnostic(failure),null,2));
 console.error('FAIL '+stage+' '+(error.name??'Error')+'; original diagnostics retained privately');process.exitCode=1;
}finally{
 cellObserver?.dispose();
 try{if(cdp)try{await cdp.detach();}catch(error){await writeFile(output+'/cdp-cleanup-error.json',JSON.stringify({name:error.name,message:error.message}));process.exitCode=1;}}
 finally{if(browser)await browser.close();}
}
