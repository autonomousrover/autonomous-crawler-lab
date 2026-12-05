'use strict';
// Both charts account for the same frozen procurement lots, in whole cents.
globalThis.CostBreakdown=(()=>{
  const groups={
    'Power & solar':['pack-protection','temperature-sensing','solar-charger','reserve-bank','reserve-management','reserve-charger','reserve-power-path','always-on-supply','solar-panel','shared-pack'],
    'Drive & stop':['motor-esc','steering-servo','stop-watchdog-rearm','actuator-gate'],
    'Compute & control':['esp32-controller','pi-compute','pi-power-switch','pi-isolation','held-lifecycle','monitoring-bus','service-debug'],
    'GNSS & antenna':['gnss-receiver','gnss-antenna'],
    'Camera':['camera'],
    'Wiring, boards & hardware':['physical-interconnect']
  };
  const category=r=>['MECH1','MECH2'].includes(r.reference)?'Chassis & enclosure':
    Object.keys(groups).find(k=>groups[k].includes(r.assembly))||'Uncategorized';
  // Largest remainders keep each displayed breakdown equal to its purchase total.
  function allocate(total,weights){
    const sum=weights.reduce((a,b)=>a+b,0);
    if(!sum)return weights.map(()=>0);
    const exact=weights.map(w=>total*w/sum),out=exact.map(Math.floor);
    const ranked=exact.map((x,i)=>({i,f:x-out[i]})).sort((a,b)=>b.f-a.f||a.i-b.i);
    const remaining=total-out.reduce((a,b)=>a+b,0);
    for(let i=0;i<remaining;i++)out[ranked[i].i]++;
    return out;
  }
  function summarize(bom,order){
    const lots=Object.values(order.procurement.items),totalCents=Math.round(order.procurement.material_cost_usd*100);
    const amounts=allocate(totalCents,lots.map(r=>r.extended_material_cost_usd));
    const categories=new Map();
    const components=lots.map((lot,i)=>{
      const rows=bom.filter(r=>r.mpn===lot.mpn&&!r.included_in);
      if(!rows.length)throw Error('No billable BOM references for '+lot.mpn);
      const split=allocate(amounts[i],rows.map(r=>r.quantity));
      rows.forEach((r,j)=>{const key=category(r);categories.set(key,(categories.get(key)||0)+split[j])});
      const descriptions=[...new Set(rows.map(r=>r.description).filter(Boolean))];
      return {mpn:lot.mpn,label:lot.mpn,description:descriptions.join('; '),cents:amounts[i]};
    }).sort((a,b)=>b.cents-a.cents||a.label.localeCompare(b.label));
    const slices=components.slice(0,10);
    if(components.length>10)slices.push({label:'Other '+(components.length-10)+' part numbers',cents:components.slice(10).reduce((s,r)=>s+r.cents,0)});
    return {totalCents,components,slices,categories:[...categories].map(([label,cents])=>({label,cents})).sort((a,b)=>b.cents-a.cents||a.label.localeCompare(b.label))};
  }
  return {summarize};
})();
