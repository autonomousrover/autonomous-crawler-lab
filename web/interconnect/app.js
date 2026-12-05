'use strict';
const by=id=>document.getElementById(id);
const set=(id,value)=>by(id).textContent=value;
const val=id=>by(id).value;
const fmt=(n,d=2)=>n==null?'Unquoted':n.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
const usd=n=>n==null?'Unquoted':'$'+fmt(n);
const bounds=r=>fmt(r.low)+'–'+fmt(r.high);
const human=str=>str.replaceAll('_',' ');
const variants=['harness','carrier'];
const titles=['Sourcing','Schematic','Breadboard','Carrier'];
const pins='https://github.com/pwdel/autonomous-crawler-lab/blob/';
let data,comparison,refs=[],order=[],limit=30,inventoryRequest=0,sheetRequest=0,sheetUrl;
function node(parent,tag,text){
  const el=document.createElement(tag);
  if(text!=null)el.textContent=text;
  parent.append(el);
  return el;
}
function link(parent,text,href){node(parent,'a',text).href=href}
const url=key=>data.assets[key].url;
function links(parent,entries){
  parent.replaceChildren();
  parent.classList.add('links');
  for(const [label,key] of entries)link(parent,label,url(key));
}
function table(parent,headers,rows){
  const box=node(parent,'div');box.className='scroll';box.tabIndex=0;
  box.setAttribute('role','region');box.setAttribute('aria-label',headers.join(', '));
  const t=node(box,'table'),head=node(node(t,'thead'),'tr'),body=node(t,'tbody');
  for(const col of headers)node(head,'th',col).scope='col';
  for(const row of rows){const tr=node(body,'tr');for(const cell of row)node(tr,'td',cell)}
}
function empty(id){by(id).replaceChildren();return by(id)}
async function get(path){
  const res=await fetch(path);
  if(!res.ok)throw Error(path+' ('+res.status+')');
  return res;
}
const cache=new Map();
function json(key){
  if(!cache.has(key))cache.set(key,get(url(key)).then(r=>r.json()).catch(e=>{cache.delete(key);throw e}));
  return cache.get(key);
}
function fail(e){set('status','Unable to load the selected record. Reload to retry. '+e.message);by('status').hidden=false}
function action(fn){return ()=>Promise.resolve().then(fn).catch(fail)}
function compare(){
  const n=val('fleet'),vendor=val('vendor'),offer=comparison.fabricators[n][vendor];
  by('comparisonWire').hidden=n!=='5';
  const pair=comparison.paired_carrier_minus_harness[n],totals=empty('totals');
  const price=offer.whole_carrier_material_if_offer_applies_usd;
  const rangeRows=[],replacement=[];
  for(const v of variants){
    const result=comparison.variants[v][n],alt=result.battery_750_replacement;
    const card=node(totals,'article');
    node(card,'div',v==='carrier'?'Junction carrier':'Modular harness').className='eyebrow';
    node(card,'strong',usd(v==='carrier'?price:result.material_usd.nominal));
    node(card,'p','Material purchase for '+n+' · '+fmt(result.installed_mass_g.nominal)+' g per rover');
    node(card,'small','Mass range '+bounds(result.installed_mass_g)+' g');
    rangeRows.push([v,bounds(result.material_usd),usd(result.consumed_usd.nominal)]);
    replacement.push([v,usd(alt.new_order_material_usd.nominal),fmt(alt.mass_replacement_g.nominal),bounds(alt.mass_replacement_g)]);
  }
  const delta=offer.carrier_minus_harness_if_offer_applies_usd;
  set('delta',(delta==null?'The supplier needs a project quote.':'At these terms, the '+(delta<0?'carrier':'harness')+' saves '+usd(Math.abs(delta))+' on materials.')+
      ' The carrier adds '+fmt(pair.installed_mass_g.nominal)+' g per rover ('+bounds(pair.installed_mass_g)+' g after matching shared parts).');
  set('scope','One 2200 mAh pack per rover. Add one '+usd(comparison.variants.harness[n].tools_usd)+' crimper per fleet if purchased. Shipping, tax, tariffs and outside assembly are unquoted. '+offer.requirements);
  const labor=empty('labor');
  table(labor,['Build','Purchase range USD','Used materials'],rangeRows);
  node(labor,'p','Carrier premium range '+bounds(pair.outlay_usd)+' USD. Labor and freight scenarios use assumed hours and rates.');
  table(labor,['Scenario','USD/h','Harness h','Carrier h','Extra freight','Carrier premium'],
    Object.entries(pair.labor_scenarios).map(([s,r])=>[s,r.rate_usd_per_hour,fmt(r.hours.harness),fmt(r.hours.carrier),usd(r.additional_carrier_fab_shipping_usd),usd(r.delta_with_labor_and_fab_shipping_usd)]));
  table(empty('replacement'),['Build','Fleet purchase','g per rover','Mass range g'],replacement);
  const large=comparison.large_junction,order=large.orders[n];
  set('large','The D-sub carries '+large.assignments.length+' contacts on '+large.unique_nets+' nets with '+large.spare_contacts.length+' spares. Pairs and hoods cost '+usd(order.large_pair_and_hoods_usd)+' versus '+usd(order.fourteen_microfit_lots_usd)+' for modular pairs in this fleet. Added mass is '+bounds(large.delta_mass_g)+' g per rover. Fanout, 92 solder cups, hood fit, aggregate current and serviceability limit this partial connector screen. Force, CSI and RF connections remain external.');
}
function suppliers(){
  by('sourcingWire').hidden=val('lot')!=='5';
  const box=empty('vendors');
  for(const [name,r] of Object.entries(comparison.fabricators[val('lot')])){
    const card=node(box,'article');
    link(card,name,r.observation.source);
    node(card,'strong',usd(r.outlay_usd)+(r.purchased?' / '+r.purchased+' boards':''));
    node(card,'p',r.requirements);
    node(card,'small',r.observation.lead_time);
    node(card,'p','Whole carrier fleet · '+usd(r.whole_carrier_material_if_offer_applies_usd));
  }
}
function wireNote(note){
  const p=note.purchase;
  const length=x=>fmt(x.required_mm/1000,3)+' m';
  const text='For five rovers the harness needs '+length(p.harness)+' of '+p.part+' ('+p.harness.spools+' spools of '+fmt(p.spool_mm/1000)+' m). The carrier needs '+length(p.carrier)+' ('+p.carrier.spools+' spools). Avoiding one '+usd(p.avoided_purchase_usd)+' spool drives the '+usd(-p.jlc_carrier_minus_harness_usd)+' saving under the JLCPCB offer. With enough wire on hand for either fleet, the JLCPCB carrier costs '+usd(p.jlc_stocked_carrier_minus_harness_usd)+' more in additional cash, holding other purchases fixed.';
  set('comparisonWire',text);
  set('sourcingWire',text);
  set('fit','Alpha '+note.wire.mpn+' insulation measures '+fmt(note.wire.nominal_insulation_od_in,3)+' ± '+fmt(note.wire.tolerance_in,3)+' in by specification. Molex lists '+note.tool.insulation_od_in.map(x=>fmt(x,3)).join('–')+' in for tool '+note.tool.tool+' and terminals '+note.tool.terminals.join(' and ')+'. '+note.qualification.gate);
  link(by('fitLinks'),'Alpha Wire construction',note.wire.source);
  link(by('fitLinks'),'Molex tooling specification',note.tool.source);
  link(by('fitLinks'),'Wire purchase & fit record',url('market/wire-purchase-and-crimp-fit.json'));
}
function sheets(){
  const v=val('design'),prefix='schematic/'+v+'/svg/rover-'+v;
  const previous=by('sheet').selectedOptions[0]?.textContent||'System hierarchy';
  const select=empty('sheet');
  for(const key of Object.keys(data.assets).filter(k=>k.startsWith(prefix))){
    const label=key.slice(prefix.length+1,-4)||'System hierarchy';
    select.add(new Option(label,key,false,label===previous));
  }
  return circuit();
}
async function circuit(){
  const seq=++sheetRequest,source=url(val('sheet')),folder='schematic/'+val('design')+'/';
  by('circuit').removeAttribute('src');empty('cadLinks');
  let dest=source;
  if(source.endsWith('.gz')){
    const res=await get(source);
    const bytes=await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    if(seq!==sheetRequest)return;
    dest=URL.createObjectURL(new Blob([bytes],{type:'image/svg+xml'}));
  }
  if(sheetUrl?.startsWith('blob:'))URL.revokeObjectURL(sheetUrl);
  sheetUrl=dest;
  by('circuit').alt=val('design')+' schematic · '+by('sheet').selectedOptions[0].text;
  by('circuit').src=dest;
  links(by('cadLinks'),[['All sheets · PDF',folder+'schematic.pdf'],['Interface schedule',folder+'interface-schedule.csv'],['Mating schedule',folder+'mating-schedule.csv'],['ERC review',folder+'erc-disposition.json']]);
  link(by('cadLinks'),'Full-size sheet',dest);
}
function layer(){
  by('layout').alt='Junction carrier · '+by('layer').selectedOptions[0].text;
  by('layout').src=url('board/review/'+val('layer'));
}
function sourceClass(r){
  if(r.included_in)return 'included_in_parent';
  const basis=val('inventory')!=='bom'?r.provenance:val('basis')==='mass'?r.mass?.provenance:r.price_basis;
  return basis?.source_kind||'unclassified';
}
function provenance(parent,label,record){
  if(!record)return;
  const p=node(parent,'p',label+' · '+human(record.source_kind||'unclassified')+'. ');
  for(const value of [record.basis,record.rationale,record.source_note,record.observed_date])if(value)node(p,'span',value+' ');
  if(record.stock_observed!=null)node(p,'span','Listed stock '+record.stock_observed+'. ');
  const cite=(source,role)=>{
    p.append(' ');
    if(typeof source==='string'&&source.startsWith('https://')){
      link(p,label+' '+role+' · '+new URL(source).hostname,source);
    }else node(p,'span',source);
  };
  if(record.source)cite(record.source,'source');
  for(const source of record.basis_sources||[])cite(source,'basis');
}
function minimum(record){
  if(record?.minimum_order==null)return 'Minimum order unknown';
  const status=record.minimum_order_verified===true?'verified':'modeled, unverified';
  return 'Minimum order '+record.minimum_order+' ('+status+')';
}
const unit=r=>r==null?'Unknown':[r.low,r.nominal,r.high].map(x=>Number(x.toPrecision(5))).join(' / ');
function drawParts(append=false){
  const bom=val('inventory')==='bom',query=val('query').trim().toLowerCase(),kind=val('kind');
  const rows=(bom?refs:order).filter(r=>(!kind||kind===sourceClass(r))&&
    [r.reference,r.description,r.mpn,r.assembly].join(' ').toLowerCase().includes(query));
  const box=by('rows'),from=append?box.children.length:0;
  if(!append){limit=30;box.replaceChildren()}
  set('matches',rows.length+' matching '+(bom?'references':'part numbers')+' · '+Math.min(rows.length,limit)+' shown');
  for(const r of rows.slice(from,limit)){
    const card=node(box,'details');
    node(card,'summary',bom?[r.reference,r.description,r.mpn].join(' · '):r.mpn+' · '+usd(r.extended_material_cost_usd)+' · '+r.purchased_quantity+' purchased');
    if(bom){
      node(card,'p',r.assembly+' · Installed quantity '+r.quantity+' · '+r.source);
      if(r.included_in)node(card,'p','Included in '+r.included_in);
      else{
        node(card,'p','Low / nominal / high · Installed mass (g) '+unit(r.mass?.installed_mass_g)+' · Unit cost (USD) '+unit(r.cost));
        provenance(card,'Mass',r.mass?.provenance);provenance(card,'Price',r.price_basis);
        node(card,'p',minimum(r.purchase)+' · Single-rover procurement record');
      }
    }else{
      node(card,'p',r.description+' · '+r.reference+' · '+r.assembly);
      node(card,'p',r.required_quantity+' required · '+r.spares+' spare · '+r.package+' · Order increment '+r.order_multiple+' · Price break '+(r.selected_price_break??'unknown')+' · '+minimum(r));
      node(card,'p','Unit price USD '+unit(r.unit_material_cost_range_usd)+' · Lot USD '+unit(r.material_cost_range_usd));
      provenance(card,'Lot price',r.provenance);provenance(card,'Order increment',r.order_multiple_basis);
    }
  }
  by('more').hidden=rows.length<=limit;
  if(append)box.children[from]?.querySelector('summary').focus();
}
function classes(){
  const s=empty('kind');
  s.add(new Option('All sources',''));
  for(const k of [...new Set((val('inventory')==='bom'?refs:order).map(sourceClass))].sort())s.add(new Option(human(k),k));
  drawParts();
}
const costColors=['#14563c','#b65b28','#347f97','#ae872a','#796696','#427f67','#b25362','#687b30','#4d6396','#9c6c48','#8a8d86'];
function costPie(id,rows,total){
  const box=empty(id),ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox','0 0 240 240');svg.classList.add('cost-pie');
  svg.setAttribute('role','img');svg.setAttribute('aria-label',rows.map(r=>r.label+' '+usd(r.cents/100)+' ('+fmt(100*r.cents/total,1)+'%)').join('; '));
  let angle=-Math.PI/2;
  rows.forEach((r,i)=>{
    if(!r.cents)return;
    const next=angle+2*Math.PI*r.cents/total,point=a=>[120+112*Math.cos(a),120+112*Math.sin(a)];
    const path=document.createElementNS(ns,'path'),title=document.createElementNS(ns,'title');
    path.setAttribute('d','M120 120 L'+point(angle).join(' ')+' A112 112 0 '+(next-angle>Math.PI?1:0)+' 1 '+point(next).join(' ')+' Z');
    path.setAttribute('fill',costColors[i%costColors.length]);path.setAttribute('stroke','#fffefa');path.setAttribute('stroke-width','1.5');
    title.textContent=r.label+' · '+usd(r.cents/100)+' · '+fmt(100*r.cents/total,1)+'%';
    path.append(title);svg.append(path);angle=next;
  });
  box.append(svg);
  const list=node(box,'ul');list.className='cost-legend';
  rows.forEach((r,i)=>{
    const item=node(list,'li'),swatch=node(item,'span');swatch.className='cost-swatch';swatch.style.backgroundColor=costColors[i%costColors.length];swatch.setAttribute('aria-hidden','true');
    const label=node(item,'span',r.label);label.title=r.description||r.label;
    node(item,'span',usd(r.cents/100)+' · '+fmt(100*r.cents/total,1)+'%').className='cost-value';
  });
}
function costBreakdown(items,lots,v,fleet){
  const r=CostBreakdown.summarize(items,lots),total=r.totalCents;
  set('costBasis',(v==='harness'?'Harness':'Carrier')+' · '+fleet+' rover'+(fleet==='1'?'':'s')+' · '+usd(total/100)+' total materials · OSH Park reference order.');
  costPie('componentPie',r.slices,total);costPie('categoryPie',r.categories,total);
  table(empty('componentCosts'),['Part number / component','Purchase USD','Share'],r.components.map(x=>[x.mpn+' · '+x.description,usd(x.cents/100),fmt(100*x.cents/total,2)+'%']));
}
async function inventory(){
  const seq=++inventoryRequest,v=val('variant'),n=val('inventory'),dir='board/'+v+'/',bom=n==='bom';
  by('costBreakdown').hidden=true;refs=[];order=[];empty('rows');empty('downloads');set('matches','Loading inventory…');by('more').hidden=true;
  const fleet=bom?'1':n;
  const outlay=comparison.variants[v][fleet].material_usd.nominal;
  set('orderBasis','OSH Park reference · '+usd(outlay)+' material purchase for '+fleet+' '+v+' rover'+(fleet==='1'?'':'s')+'. The reference prices the carrier board at the OSH Park area rate. Comparison lets you substitute another bare-board offer. The inventory and downloads use the reference.');
  by('basis').disabled=!bom;if(!bom)by('basis').value='price';
  const path=bom?'complete-bom':'order-'+n;
  const [items,lots]=await Promise.all([json(dir+'complete-bom.json'),json(dir+'order-'+fleet+'.json')]);
  if(seq!==inventoryRequest)return;
  costBreakdown(items,lots,v,fleet);by('costBreakdown').hidden=false;
  if(bom)refs=items.map(r=>({...r,purchase:lots.procurement.items[r.mpn]}));
  else order=Object.values(lots.procurement.items).map(r=>{
    const group=items.filter(i=>i.mpn===r.mpn);
    const names=k=>[...new Set(group.map(i=>i[k]))].join(', ');
    return {...r,reference:names('reference'),assembly:names('assembly'),description:names('description')};
  });
  const download=bom?'Complete BOM':'OSH Park reference order';
  links(by('downloads'),[[download+' · CSV',dir+path+'.csv'],[download+' · JSON',dir+path+'.json'],['Mass breakdown · CSV',dir+'mass-breakdown.csv'],['Wire cut list · CSV',dir+'wire-cut-list.csv']]);
  table(empty('massClasses'),['Evidence','Nominal g','Range g'],Object.entries(comparison.variants[v]['1'].mass_by_source_g).map(([k,r])=>[human(k),fmt(r.nominal),bounds(r)]));
  classes();
}
const resources={
  compare:[['Decision report','board/decision.md'],['Recorded comparison · JSON','board/comparison.json']],
  large:[['Connector observations','market/large-junction-observations.json']],
  source:[['Market records','config/market.json'],['DigiKey observations','market/connector-price-observations.json'],['Manufacturer masses','market/manufacturer-connector-masses.json'],['Preliminary cost & quantity study','market/quantity-and-mass-comparison.md']],
  software:[['Autodesk documentation records','market/tools-capabilities-followup.json']],
  requirements:[['Independent checklist','config/requirements.json'],['Circuit model','config/model.json'],['Operating envelopes','config/operating-envelopes.json']],
  fixture:[['Open full fixture viewer ↗','fixture/review.html'],['Fritzing project · FZZ','fixture/native/rover.fzz'],['Numbered connections','schedule/connections.csv'],['Pin index','schedule/pin-index.csv'],['Fixture BOM','schedule/fixture-bom.csv']],
  trials:[['All trial records','fixture/cases.json'],['Electrical protocol','schedule/electrical-protocol.md'],['Stop & rearm figure','fixture/stop-rearm.png']],
  board:[['Native project & manufacturing review · ZIP','board/junction-manufacturing-review.zip'],['Bare-board fabrication · ZIP','board/junction-fabrication.zip'],['Junction schematic · PDF','board/review/junction-schematic.pdf']],
  assembly:[['DRC','board/review/drc.json'],['Assembly reconciliation','board/review/assembly-reconciliation.json'],['Placement','board/review/placement.csv'],['Header BOM','board/review/junction-bom.csv'],['Header & land schedule','board/review/header-land-wire-assignments.csv']]
};
function evidence(){
  const figures=['figures/sourcing-043.png','figures/schematic-044.png','fixture/electrical-results.png','board/cost-comparison.png'];
  const runs=['figures','schematic','fixture','board'];
  Object.entries(data.notebooks).forEach(([id,href],i)=>{
    const title=id.slice(-3)+' · '+titles[i];
    link(by('records'),title,href);
    const row=node(by('evidence'),'div');
    links(row,[[title+' figure',figures[i]],['Run manifest',runs[i]+'/manifest.json']]);
    const raw=data.assets[runs[i]+'/manifest.json'];
    link(row,'Pinned run '+raw.commit.slice(0,7),pins+raw.commit+'/'+raw.source);
    const captures=Object.keys(data.assets).filter(k=>k.startsWith('captures/stage-'+id.slice(-3)+'/'));
    if(captures.length){
      const details=node(by('evidence'),'details');
      node(details,'summary',title+' · Browser captures & provenance');
      links(node(details,'div'),captures.map(k=>[k.split('/').pop(),k]));
    }
  });
}
function navigate(){
  const target=location.hash.slice(1);
  const panels=[...by('panels').children];
  const panel=panels.find(x=>x.id===target)||panels[0];
  for(const section of panels)section.hidden=section!==panel;
  for(const a of by('views').children){
    if(a.hash==='#'+panel.id)a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
  if(panel.id==='rover-breadboard-045'&&!by('fixture').hasAttribute('src'))by('fixture').src=url('fixture/review.html');
  if(panel.id==='parts')return inventory();
  if(panel.id==='electrical-interface-closure-044')return sheets();
}
async function start(){
  data=await (await get('display.json')).json();
  const [cost,requirements,board,wire]=await Promise.all(['board/comparison.json','config/requirements.json','board/review/native-board.json','market/wire-purchase-and-crimp-fit.json'].map(json));
  wireNote(wire);
  comparison=cost;
  for(const key of Object.keys(cost.fabricators['1']))by('vendor').add(new Option(key,key,false,key==='OSH Park'));
  for(const img of document.querySelectorAll('[data-art]'))img.src=url(img.dataset.art);
  for(const el of document.querySelectorAll('[data-links]'))links(el,resources[el.dataset.links]);
  const t=data.tools,r=data.results;
  set('versions','Open-source KiCad '+t.kicad+' produced the circuit sheets and board checks. Fritzing '+t.fritzing+' exported the fixture. ngspice '+t.ngspice+' ran '+r.counts.analog+' electrical cases. Separate host models recorded '+r.counts.lifecycle+' lifecycle and '+r.counts.qualification+' qualification cases.');
  set('reserve','At '+fmt(r.reserve_w)+' W, reserve power lasts '+fmt(r.fresh_seconds,3)+' s fresh and '+fmt(r.aged_seconds,3)+' s aged after the shutdown request. Both cut off before the '+fmt(r.deadline_s,4)+' s deadline. The low Pi rail reaches '+fmt(r.low_pi_v,3)+' V. Stop sensing consumes '+r.stop_wh.map(x=>fmt(x,3)).join('–')+' Wh/day.');
  set('geometry',board.dimensions_mm.join(' × ')+' mm · '+board.layers+' layers · 13 keyed headers · 44 populated contacts · 96 electrical pads');
  set('drop','The conservative shared-ground screen reaches '+fmt(cost.trace_screen.GND.pessimistic_trace_drop_v,3)+' V of copper drop under simultaneous allocated loads. Measure the actual return path, contact losses and heating.');
  const mount=cost.junction_mount;
  set('mount',mount.count+' '+mount.standoff_length_mm+' mm female/female standoffs with M2.5 × '+mount.screw_length_mm+' mm screws. '+mount.basis);
  table(by('requirements'),['Assembly','Required interfaces'],requirements.assemblies.map(r=>[r.function,r.interfaces.join(' · ')]));
  const handlers={fleet:compare,vendor:compare,lot:suppliers,design:sheets,sheet:circuit,layer,variant:inventory,inventory,basis:classes,kind:()=>drawParts()};
  for(const [key,fn] of Object.entries(handlers))by(key).onchange=action(fn);
  by('query').oninput=()=>drawParts();by('more').onclick=()=>{limit+=30;drawParts(true)};
  compare();suppliers();layer();evidence();
  by('status').hidden=true;by('panels').hidden=false;
  addEventListener('hashchange',action(navigate));
  await navigate();
}
start().catch(fail);
