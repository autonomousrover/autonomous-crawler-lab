const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const code=fs.existsSync('web/interconnect/costs.js')?fs.readFileSync('web/interconnect/costs.js','utf8'):'';
const context={};vm.runInNewContext(code,context);
test('all frozen purchase orders reconcile by component and category',()=>{
  assert.equal(typeof context.CostBreakdown?.summarize,'function','cost breakdown helper is missing');
  for(const variant of ['harness','carrier'])for(const fleet of [1,5]){
    const dir=`results/junction-carrier/run-05/${variant}/`;
    const bom=JSON.parse(fs.readFileSync(dir+'complete-bom.json'));
    const order=JSON.parse(fs.readFileSync(dir+`order-${fleet}.json`));
    const r=context.CostBreakdown.summarize(bom,order);
    assert.equal(r.totalCents,Math.round(order.procurement.material_cost_usd*100));
    for(const rows of [r.components,r.categories,r.slices])assert.equal(rows.reduce((s,x)=>s+x.cents,0),r.totalCents);
    assert.equal(r.components.length,Object.keys(order.procurement.items).length);
    assert.ok(r.categories.every(x=>x.label!=='Uncategorized'));
    assert.equal(r.slices.length,11);
    assert.ok(!r.components.some(x=>x.mpn==='0640160201'));
  }
});
test('shared purchase lots allocate by required quantities without billing included children',()=>{
  assert.equal(typeof context.CostBreakdown?.summarize,'function');
  const r=context.CostBreakdown.summarize([
    {reference:'R1',mpn:'shared',assembly:'solar-charger',quantity:1},
    {reference:'R2',mpn:'shared',assembly:'camera',quantity:3},
    {reference:'R3',mpn:'shared',assembly:'gnss-receiver',quantity:100,included_in:'MOD2'},
  ],{procurement:{material_cost_usd:1.01,items:{shared:{mpn:'shared',extended_material_cost_usd:1.01}}}});
  assert.equal(r.categories.find(x=>x.label==='Power & solar').cents,25);
  assert.equal(r.categories.find(x=>x.label==='Camera').cents,76);
  assert.equal(r.categories.length,2);
});
