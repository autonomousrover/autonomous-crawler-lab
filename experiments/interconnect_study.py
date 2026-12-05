"""Whole-rover economics and bounded alternatives for the routed 046 junction."""
import csv
import json
import math
from collections import Counter,defaultdict
from decimal import Decimal
from pathlib import Path

from .interconnect_carrier import HEADERS,ROOT,SCHEDULE
from .interconnect_data import validate_model,variant_components
from .interconnect_economics import variant_report,procurement_order

KEYS=('low','nominal','high')
CONFIG=ROOT/'configs/interconnect'
SOURCES=ROOT/'research/sources/interconnect-2026-12-04'
FAB='JUNCTION-046-94X66'
SOLDER='SAC305-JOINT-EQUIVALENT'
SCREWS='ISO4762-M2.5x8-A2'
STANDOFFS='M2.5-6MM-NYLON-FF'


def read(path):
    return json.loads(path.read_text())


def save(path,obj):
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


def tabulate(path,rows):
    if not rows:
        raise ValueError('empty table')
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows([{k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows])


def source_model():
    return read(CONFIG/'model.json')


def span(low,nominal,high):
    return dict(zip(KEYS,(low,nominal,high)))


def paired(before,after):
    """Net quantities at each identical unit basis before propagating uncertainty."""
    quantities=Counter()
    ranges={}
    for sign,items in [(-1,before),(1,after)]:
        for mpn,row in items.items():
            u=row['unit']
            key=(mpn,json.dumps(row['basis'],sort_keys=True),*(u[k] for k in KEYS))
            quantities[key]+=sign*row['quantity']
            ranges[key]=u
    total=dict.fromkeys(KEYS,0.)
    for key,n in quantities.items():
        u=ranges[key]
        for k,choice in zip(KEYS,KEYS if n>=0 else reversed(KEYS)):
            total[k]+=n*u[choice]
    return {k:round(v,6) for k,v in total.items()}


def fabricators(market,dimensions,units):
    result={}
    for info in market['fabricator_observations']:
        vendor=info['vendor']
        lot=info['advertised_lot_pieces']
        limits=info.get('promotional_max_dimensions_mm')
        fits=all(a<=b for a,b in zip(sorted(dimensions),sorted(limits))) if limits else None
        lots=math.ceil(units/lot) if lot else None
        if vendor=='OSH Park':
            price=math.prod(dimensions)/25.4**2*info['material_usd_per_square_inch_per_lot']
        else:
            price=info['starting_material_usd']
        result[vendor]=dict(observation=info,dimensions_mm=dimensions,dimensions_eligible=fits,
                             purchased=lots*lot if lots else None,
                             outlay_usd=round(lots*price,2) if lots and fits is not False else None,
                             requirements={'JLCPCB':'Gerber and Excellon ZIP. Verify standard 2-layer stackup, finish, options and offer eligibility.',
                             'PCBWay':'Gerber and drills, BOM and centroids for assembly. Verify offer eligibility after engineering review.',
                             'OSH Park':'Standard two-layer 1.6 mm FR4, nominal 1 oz copper; KiCad board or plotted files. Confirm drill/annulus/finish via manufacturer review.',
                             'AISLER':'Native KiCad or manufacturing data. Checkout calculates price, quantity, timing and assembly.'}[vendor])
    return result


def board_mass(b):
    area=math.prod(b['dimensions_mm'])-b['drill_area_mm2']
    cps=sum(b['copper_area_mm2'])
    # Stackup target: 1.51 mm core, 2 x 35 um copper and 2 x 10 um solder mask.
    # Low/high are tolerance scenarios, not manufacturing statistics.
    vals=[]
    for core,density,foil,plating,mask in [(1.40,1.75,.030,.015,.006),(1.51,1.85,.035,.025,.010),(1.64,1.95,.045,.035,.020)]:
        laminate=area*core*density/1000
        copper=(cps*foil+b['plated_perimeter_mm']*core*plating)*8.96/1000
        vals.append(laminate+copper+2*area*mask*1.25/1000)
    return span(*vals)


def offer(mpn,prices,lot,note):
    return dict(mpn=mpn,source_kind='design_assumption',rationale=note,prices={str(lot):prices},
                package=f'{lot}-unit lot',order_multiple=lot,minimum_order=lot,minimum_order_verified=False,
                minimum_displayed_price_quantity=lot)


def final_inputs(b):
    model=source_model()
    coverage=validate_model(model,read(CONFIG/'requirements.json'))
    market=read(CONFIG/'market.json')
    for p in model['components']:
        if p['reference']=='MECH15':
            p.update(mpn=FAB,value='046 routed 94 x 66 mm passive junction',fabrication_batch=3)
            p['mass_g']=dict(**board_mass(b),source_kind='calculation',rationale='Native drilled area, 1.51 mm FR4 core, routed copper polygons and barrel perimeter; density/foil/plating and mask tolerance scenarios.')
            p['cost']=dict(source_kind='calculation',rationale='OSH Park standard two-layer $5/in² for three; finished outline area. No delivery or assembly quote.')
    observed=next(x for x in market['fabricator_observations'] if x['vendor']=='OSH Park')
    lot_price=Decimal(str(math.prod(b['dimensions_mm'])))*5/Decimal('645.16')
    per_board=float(lot_price/3)
    market['items'][FAB]=dict(offer(FAB,span(per_board,per_board,per_board),3,'Area × OSH Park published $5/in²/three. Refer to source.'),source_kind='calculation',basis_sources=[observed['source']])
    note='Unquoted SAC305 wire; one budget spool supplies 1000 nominal 0.05 g deposit-equivalents, about 50 g. Actual wetting, feed waste and existing bench stock vary.'
    market['items'][SOLDER]=offer(SOLDER,span(.006,.012,.025),1000,note)
    for variant,qty in [('harness',160),('carrier',256)]:
        # Common cable and terminal solder is outside fitted component solder on support PCBs.
        # 96 extra = 13 four-pin headers including unused contact tails + 44 populated wire lands.
        model['components'].append(dict(reference='MAT046',mpn=SOLDER,variants=[variant],quantity=qty,
                assembly='physical-interconnect',kind='consumable',value='Cable and junction solder deposit equivalents',pins={},
                cost=dict(source_kind='design_assumption',rationale=note),mass_g=dict(source_kind='design_assumption',
                rationale='160 equivalent common field-wire deposits (budget), plus actual 96 junction joints on carrier; 0.025/0.05/0.10 g retained metal per deposit.',**span(.025,.05,.10))))
    for base,ref,qty in [('MECH6','FIX046A',8),('MECH7','FIX046B',4)]:
        source=next(x for x in model['components'] if x['reference']==base)
        model['components'].append(dict(source,reference=ref,variants=['carrier'],quantity=qty,
              value='Four junction standoffs with a screw at each end' if qty==8 else 'Four junction mounting standoffs'))
    return model,market,coverage


def order_items(report,kind):
    result={}
    for mpn,r in report['procurement']['items'].items():
        result[mpn]={'quantity':r['purchased_quantity' if kind=='outlay' else 'required_quantity'],
                     'unit':r['unit_material_cost_range_usd'],'basis':r['provenance']}
    return result


def mass_items(report):
    masses={}
    for r in report['installed_mass']['items'].values():
        key=(r['mpn'],json.dumps(r['unit_mass_g'],sort_keys=True),json.dumps(r['provenance'],sort_keys=True))
        group=masses.setdefault(str(key),dict(unit=r['unit_mass_g'],basis=r['provenance'],quantity=0))
        group['quantity']+=r['installed_quantity']
    return masses


def material_used(report):
    return {k:round(sum(r['required_quantity']*r['unit_material_cost_range_usd'][k] for r in report['procurement']['items'].values()),2) for k in KEYS}


def battery_swap(report,units):
    bt=report['installed_mass']['items']['BT1']
    pack=report['procurement']['items'][bt['mpn']]
    bundled=span(35,60,80)
    return {'installed_pack':'One donor-bundled Redcat RER31100 instead of one Gens 2200. No second pack.',
            'installed_pack_g':bundled,'source':'configs/solar/revision-inventory.csv; provisional Redcat mass bounds',
            'mass_replacement_g':{k:round(report['installed_mass']['total_g'][k]-bt['installed_mass_g'][k]+bundled[k],3) for k in KEYS},
            'paired_mass_change_g':paired({'Gens':dict(quantity=1,unit=bt['installed_mass_g'],basis='manufacturer')},{'Redcat':dict(quantity=1,unit=bundled,basis='allocated')}),
            'new_order_material_usd':{k:round(report['procurement']['material_cost_range_usd'][k]-pack['material_cost_range_usd'][k],2) for k in KEYS},
            'avoided_purchase_usd':pack['extended_material_cost_usd'],'units':units,
            'scope':'Pack-only sensitivity on fixed remaining materials. Connector adapters, cell-tap/keying and charging permission unresolved. Physical raw pair remains external; 750 mAh substitution is not a qualified pin-compatible build.'}


def screen_large(model,market):
    source=read(SOURCES/'large-junction-observations.json')
    pins=[]
    for j in source['selected_signal_junctions']:
        for pin,net in j['pins'].items():
            if net:
                pins.append(dict(contact=len(pins)+1,from_housing=j['connector'],cavity=pin,net=net))
    if len(pins)!=46 or len({r['net'] for r in pins})!=35 or not {'CELL_N','GND'}.issubset({r['net'] for r in pins}):
        raise ValueError('large-junction identities')
    required={'0430250400':14,'0430200400':14,'0430300007':46,'0430310007':46}
    hist={p['mpn']:p['mass_g'] for p in model['components'] if p['mpn'] in required}
    removed_g={k:sum(n*hist[m][k] for m,n in required.items()) for k in KEYS}
    wire=next(p['mass_g'] for p in model['components'] if p['mpn']=='3050 BK005')
    # Bounds intentionally encompass unknown connector/hood and fanout dimensions.
    parts={'two connector bodies':span(16,32,60),'two hoods plus supplied mounting hardware':span(14,30,60),
           '92 solder deposits':span(2.3,4.6,9.2),'sleeves and fanout restraint':span(2,6,16),
           '46 additional fanout runs, 20/50/120 mm each':{k:46*l*wire[k] for k,l in zip(KEYS,[20,50,120])}}
    comparison={}
    for units in [1,5]:
        old=procurement_order({m:q*units for m,q in required.items()},market)
        partial=source['partial_material_arithmetic']['one_pair_usd' if units==1 else 'five_pairs_usd']
        comparison[units]=dict(fourteen_microfit_lots_usd=old['material_cost_usd'],large_pair_and_hoods_usd=partial,
            connector_order_delta_usd=round(partial-old['material_cost_usd'],2),
            added_consumables_and_fanout_usd_per_rover=span(2,7,20),extra_fleet_tooling_usd=None)
    return dict(assignments=pins,spare_contacts=[47,48,49,50],unique_nets=35,manufacturer=source['manufacturer_characteristics'],
        mass_basis='Engineering bounds per rover, bodies/hoods unweighed; fanout increments relative to retained equivalent source cuts.',
        removed_microfit_g=removed_g,added_parts_g=parts,delta_mass_g={k:round(sum(v[k] for v in parts.values())-removed_g[k],3) for k in KEYS},
        orders=comparison,service='One operation disconnects 14 functions; 92 solder cups plus separate fanouts and restraint. 3 A single contact catalogue rating cannot be multiplied by 50. CELL_N raw sensing and protected GND remain electrically isolated; shared-shell fault, EMI, aggregate heating and cross-vendor hood fit unqualified. Native 500 mm CSI and 200 mm SMA coax, pack, drive, reserve and solar power remain separate.',
        tooling='The 14 Micro-Fit pairs account for this family crimper in this design. Its $184.72 cash could be avoided if all remaining connections can use available tools; soldering, other crimp tools and test equipment must still be available. Full landed third-variant outlay remains unresolved.')


def produce(b,out):
    model,market,coverage=final_inputs(b)
    summary={'coverage':coverage,'lot_vendor':'OSH Park published area rate, 3-board lot. Alternative advertised offers below.',
             'fabricators':{},'variants':{},'paired_carrier_minus_harness':{},'large_junction':screen_large(model,market)}
    reports={}
    for variant in ('harness','carrier'):
        folder=out/variant
        folder.mkdir()
        parts=variant_components(model,variant)
        entries=summary['variants'][variant]={}
        wire_table=list(csv.DictReader((SCHEDULE.parent/variant/'wire-cut-list.csv').open()))
        cuts=Counter()
        for cut in wire_table:
            cuts[cut['awg']]+=int(cut['length_mm'])
        wires={'20':'3053 BK005','24':'3050 BK005'}
        for gauge,mpn in wires.items():
            if sum(p['quantity'] for p in parts if p['mpn']==mpn and 'included_in' not in p)!=cuts[gauge]:
                raise ValueError('Wire BOM differs from individual scheduled cut lengths')
        for units in (1,5):
            report=variant_report(model,market,variant,units)
            reports[variant,units]=report
            save(folder/f'order-{units}.json',report)
            tabulate(folder/f'order-{units}.csv',list(report['procurement']['items'].values()))
            entries[units]=dict(material_usd=report['procurement']['material_cost_range_usd'],consumed_usd=material_used(report),
                                installed_mass_g=report['installed_mass']['total_g'],tools_usd=report['tooling']['material_cost_usd'],
                                mass_by_source_g=report['installed_mass']['by_source_kind_g'],wire_lengths_mm=cuts,
                                battery_750_replacement=battery_swap(report,units))
            if units==1:
                costs=report['procurement']['items']
                rows=[]
                for p in parts:
                    included=p.get('included_in')
                    qty=p['quantity'] if 'quantity' in p else None
                    mass=report['installed_mass']['items'].get(p['reference'])
                    rows.append(dict(reference=p['reference'],mpn=p['mpn'],description=p['value'],assembly=p['assembly'],
                           included_in=included,quantity=qty,footprint=p.get('footprint',''),source=p.get('source',''),
                           mass=mass,cost=None if included else costs[p['mpn']]['unit_material_cost_range_usd'],
                           price_basis=None if included else costs[p['mpn']]['provenance']))
                save(folder/'complete-bom.json',rows)
                tabulate(folder/'complete-bom.csv',rows)
                tabulate(folder/'mass-breakdown.csv',[{'reference':r,**i} for r,i in report['installed_mass']['items'].items()])
                tabulate(folder/'wire-cut-list.csv',wire_table)
    for units in (1,5):
        a,c=[reports[v,units] for v in ('harness','carrier')]
        pair={'installed_mass_g':paired(mass_items(a),mass_items(c))}
        for key in ('outlay','consumed'):
            delta=paired(order_items(a,key),order_items(c,key))
            pair[key+'_usd']={k:round(v,2) for k,v in delta.items()}
        common=0.
        for mpn,ar in a['procurement']['items'].items():
            cr=c['procurement']['items'].get(mpn)
            if cr and cr['unit_material_cost_range_usd']==ar['unit_material_cost_range_usd'] and cr['provenance']==ar['provenance']:
                common+=min(ar['purchased_quantity'],cr['purchased_quantity'])*ar['unit_material_cost_usd']
        pair['shared_matched_procurement_usd']=round(common,2)
        pair['unmatched_procurement_usd']={v:round(reports[v,units]['procurement']['material_cost_usd']-common,2) for v in ('harness','carrier')}
        summary['fabricators'][units]=fabricators(market,b['dimensions_mm'],units)
        labor={}
        for name,rate,common,crimp,joint,mount,setup,ship in [
            ('owned bench',0,8,1,.6,4,0,0),('repeat build',30,16,2,1,8,0,15),('first spin',70,32,3,2,12,120,40)]:
            hours={'harness':units*(common+92*crimp/60),'carrier':units*(common+(48*crimp+96*joint+mount)/60)+setup/60}
            labor[name]=dict(rate_usd_per_hour=rate,common_hours_each=common,crimp_minutes=crimp,solder_joint_minutes=joint,
                carrier_mount_minutes=mount,carrier_setup_minutes_per_fleet=setup,hours=hours,
                additional_carrier_fab_shipping_usd=ship,
                delta_with_labor_and_fab_shipping_usd=round(pair['outlay_usd']['nominal']+(hours['carrier']-hours['harness'])*rate+ship,2),
                full_scenario_before_tax_tariff_usd={v:round(reports[v,units]['procurement']['material_cost_usd']+
                    reports[v,units]['tooling']['material_cost_usd']+hours[v]*rate+(ship if v=='carrier' else 0),2) for v in hours})
        pair['labor_scenarios']=labor
        pair['break_even_hours_saved_at_30_usd_per_hour_before_delivery']=round(pair['outlay_usd']['nominal']/30,4)
        summary['paired_carrier_minus_harness'][units]=pair
    summary['limits']=['Scenario hours are unmeasured. Common 8/16/32 hours per rover includes module/harness assembly and test. Nominal fleet material + one crimper + labor + incremental board freight; shared shipping, tax, tariff and outside assembly unquoted.',
        'Nominal incremental decision weights: 1 USD per dollar cash, labor at the stated hourly rate. Mass is a separate minimize-grams objective, with no invented price per gram. Service objectives are reported qualitatively.',
        '13 routed headers, 44 populated cavities, 8 NCs, 44 solder lands; 14th raw pack thermistor uses the same external J1539/J1540 wire pair on both finalists.',
        'Support PCBs remain individually itemized unbuilt assemblies. The 373.7307 g CAD enclosure and donor glider appear once. No hardware has been fabricated, weighed, qualified or energized.',
        'One 2200 mAh Gens pack with inhibited charge link. Reserve depletion aged 4.795 s and fresh 8.005 s precede 9.9405 s timeout. Low Pi 4.656 V fails 4.75 V. No mission rerun.']
    save(out/'comparison.json',summary)
    tabulate(out/'large-junction-pinout.csv',summary['large_junction']['assignments'])
    return summary
