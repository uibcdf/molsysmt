/** Resolve the real Add-ons shell through its asynchronous bootstrap states. */
export async function observeMolecularControllers(page){
  // Retain actual runtime objects without changing a command or its result.
  // The same observation route serves ordinary widgets and canvas popups.
  await page.addInitScript(()=>{
    let runtime;window.__controllers=[];
    Object.defineProperty(window,'__molsysviewer_anywidget_runtime__',{configurable:true,get:()=>runtime,set(value){
      runtime=value;const C=value?.module?.MolSysViewerController;if(!C)return;
      const trace=window.__initialCanvasTrace;
      trace?.runtimeAvailable();
      const create=C.create;C.create=async function(...args){
        trace?.controllerStarted(args[0]);
        const c=await create.apply(this,args);
        window.__controllers.push(c);
        trace?.controllerReady(c,args[0]);
        return c;
      };
    }});
    const open=window.open.bind(window);
    window.open=(...args)=>{
      const win=open(...args);if(!win)return win;
      const append=win.Node.prototype.appendChild;
      win.Node.prototype.appendChild=function(node){
        if(node.tagName==='SCRIPT'&&node.textContent.includes('await boot(module)'))node.textContent=node.textContent.replace('await boot(module)',`const create=module.MolSysViewerController.create;
          module.MolSysViewerController.create=async function(...args){const c=await create.apply(this,args);window.__controllers=[...(window.__controllers||[]),c];return c;};await boot(module)`);
        return append.call(this,node);
      };
      return win;
    };
  });
}

const studioModules = {
  basic: ['Basic','basic'], build: ['Build','chemistry'], topology: ['Topology','analysis'],
  structure: ['Structures','geometry'], chemical_states: ['Chemical States','analysis'],
  pbc: ['PBC','geometry'], physchem: ['PhysChem','analysis'],
  molecular_mechanics: ['Molecular Mechanics','analysis'], interactions: ['Interactions','analysis'],
};
const editorControls = {
  basic: '.msm-system [data-heading]', geometry: '[data-geometry-heading]',
  chemistry: '.msm-chemistry [data-task]', analysis: '.msm-analysis [data-task]',
};

export async function openMolecularPanel(page,panel,root=page,editor=studioModules[panel][1]){
  const tab=root.locator('[data-molsysviewer-addon-workspace-tab="molsysmt"]');
  await tab.waitFor({state:'attached'});
  const toggle=root.getByTitle('Panel mode (N / W)',{exact:true});
  if(!await tab.isVisible()&&await toggle.count()){
    const hot=root.getByRole('button',{name:'Show canvas controls',exact:true});
    await hot.focus();await page.keyboard.press('Enter');await toggle.click();
  }
  // The host can finish selecting Add-ons while click is waiting for layout.
  // Follow the same semantic header in its current or selectable form.
  if(!await tab.isVisible())await root.locator('[data-molsysviewer-panel-stack-option="addons"], [data-molsysviewer-panel-stack-current="addons"]').click();
  await tab.waitFor({state:'visible'});
  const task=root.getByLabel(studioModules[panel][0]+' task',{exact:true});
  if(!await task.isVisible()){
    await tab.click();
    await root.locator(`[data-molsysviewer-addon-panel-tab="${panel}"]`).click();
    await task.waitFor();
  }
  const group=root.locator('[data-tool-group]');
  if(await group.count()&&await group.inputValue()!==editor)await group.selectOption(editor);
  await root.locator(editorControls[editor]).waitFor();
}

/** Observe bounded receiving state without changing runtime messages or waits. */
export async function molecularReceivingSnapshot(page) {
  return page.evaluate(() => ({
    kernel_status: document.querySelector('.jp-StatusBar')?.textContent?.slice(-240) ?? null,
    output_error_count: document.querySelectorAll('.jp-OutputArea-error').length,
    canvas_output_count: document.querySelectorAll('[data-molsysviewer-canvas-output]').length,
    controllers: (window.__controllers ?? []).slice(0, 32).map((controller, index) => {
      try {
        return {
          index,
          canvas_connected: controller.canvasHost?.isConnected ?? null,
          atom_count: controller.getStructureData()?.elementCount ?? null,
          structure_index: controller.trajectory?.getTrajectoryState()?.currentFrame ?? null,
          selected_atom_count: controller.currentActiveSelection?.atom_indices?.length ?? null,
        };
      } catch (error) {
        return {index, observation_error: String(error).slice(0, 240)};
      }
    }),
  }));
}
