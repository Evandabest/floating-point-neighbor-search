"""Regenerate report exhibits from saved measurements; does not run experiments."""
from pathlib import Path
import csv
import json
import hashlib
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MAIN = ROOT / 'results/preliminary-main-2026-11-27'
FOLLOW = ROOT / 'results/centered-precision-controlled-2026-11-27'
FIG = HERE / 'figures'
FIG.mkdir(exist_ok=True)
def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))
rows = read(MAIN / 'measurements.csv')
follow = read(FOLLOW / 'measurements.csv')
summary = json.loads((ROOT/'benchmarks/preliminary-main-2026-11-27/summary.json').read_text())
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
    'axes.spines.right':False,'axes.titleweight':'bold','pdf.fonttype':42,'savefig.dpi':240})
colors = ['#bf4b32','#24647e','#41866b','#8c659e','#747474','#c69836']
names = {'direct':'Direct differences','expanded':'Expanded identity','center_after':'Center after storage',
    'center_before':'Center before storage','faiss_threshold_high':'Faiss high threshold',
    'faiss_threshold_low':'Faiss low threshold'}
def save(fig,name):
    fig.savefig(FIG/f'{name}.pdf',bbox_inches='tight')
    fig.savefig(FIG/f'{name}.png',bbox_inches='tight')
    plt.close(fig)
def selected(dtype,method,family=None):
    return [r for r in rows if r['dtype']==dtype and r['method']==method and (family is None or r['family']==family)]
def unique(a): return sum(r['stored_tie_count']=='1' for r in a)
def failures(a): return sum(r['unique_stored_failure']=='True' for r in a)
def ideal(a): return sum(r['correct_ideal']=='False' for r in a)

# Paired endpoints; denominators printed explicitly rather than hidden in percentages.
methods=list(names)
fig,axs=plt.subplots(1,2,figsize=(10,4.4),sharey=True)
for ax,metric,title in zip(axs,[lambda a:failures(a)/unique(a),lambda a:ideal(a)/len(a)],
                          ['Unique stored-geometry failures','Original-geometry failures (ties accepted)']):
    for i,m in enumerate(methods):
        a=selected('float32',m); value=metric(a)*100
        ax.barh(i,value,color=colors[i],height=.65)
        n=failures(a) if ax is axs[0] else ideal(a); d=unique(a) if ax is axs[0] else len(a)
        ax.text(value+.8,i,f'{n:,}/{d:,}',va='center',fontsize=8)
    ax.set_xlim(0,82);ax.set_xlabel('Incorrect selections (%)');ax.set_title(title,fontsize=10)
    ax.grid(axis='x',alpha=.18);ax.set_axisbelow(True)
axs[0].set_yticks(range(len(methods)),[names[m] for m in methods]);axs[0].invert_yaxis()
fig.tight_layout();save(fig,'01_overall_correctness')

# Separate dtype and dimension; offset family only, each point pools three seeds.
fig,axs=plt.subplots(2,2,figsize=(9,6),sharex=True,sharey=True)
offset_data=[]
for ax,(dtype,dim) in zip(axs.flat,[(t,d) for t in ['float32','float64'] for d in [64,256]]):
    for m,col in zip(['direct','expanded','center_after'],colors):
        a=[r for r in selected(dtype,m,'offset') if int(r['dimension'])==dim]
        xs=sorted({int(r['offset_exponent']) for r in a}); ys=[]
        for x in xs:
            group=[r for r in a if int(r['offset_exponent'])==x]; n=unique(group); f=failures(group)
            ys.append(100*f/n if n else np.nan)
            offset_data.append([dtype,dim,m,x,f,n])
        ax.plot(xs,ys,'o-',label=names[m],color=col,markersize=4)
    ax.set_title(f'{dtype}, {dim} dimensions');ax.set_ylim(-3,105);ax.grid(alpha=.2)
for ax in axs[-1]:ax.set_xlabel('Common coordinate offset exponent a (offset = 2^a)')
for ax in axs[:,0]:ax.set_ylabel('Unique stored failures (%)')
axs[0,0].legend(fontsize=8);fig.tight_layout();save(fig,'02_offset_sensitivity')

fig,axs=plt.subplots(1,2,figsize=(9,4.3))
families=['ordinary','offset','ranking_gap','input_resolution']
for i,m in enumerate(['direct','expanded','center_after','center_before']):
    a=[selected('float32',m,f) for f in families]
    x=np.arange(4)+(i-1.5)*.19
    axs[0].bar(x,[100*ideal(g)/len(g) for g in a],.19,label=names[m],color=colors[i])
axs[0].set_xticks(range(4),['Ordinary','Offset','Small gap','Input\nresolution']);axs[0].set_ylabel('Original-geometry failures (%)')
axs[0].legend(fontsize=7);axs[0].set_title('Original answer preservation')
for i,f in enumerate(families):
    a=selected('float32','direct',f);n=unique(a);t=len(a)-n
    axs[1].bar(i,100*n/len(a),color=colors[1]);axs[1].bar(i,100*t/len(a),bottom=100*n/len(a),color='#d7c9ae')
    axs[1].text(i,103,f'{n}/{len(a)}',ha='center',fontsize=8)
axs[1].set_xticks(range(4),['Ordinary','Offset','Small gap','Input\nresolution']);axs[1].set_ylim(0,117)
axs[1].set_ylabel('Float32 query share (%)');axs[1].set_title('Unique minima (blue) and exact ties (tan)')
fig.tight_layout();save(fig,'03_storage_and_families')

fm=['expanded32','products32_sum32','products32_sum64','expanded64','expanded64_output32','direct32']
fl=['Expanded float32','Matched float32 sum','Float64 sum only','Float64 products + sum','Widen, then output float32','Direct float32']
fig,axs=plt.subplots(1,2,figsize=(10,4.2),sharey=True)
for ax,cond in zip(axs,['center_after','center_before']):
    for i,m in enumerate(fm):
        a=[r for r in follow if r['condition']==cond and r['method']==m];n=unique(a);f=failures(a)
        ax.barh(i,100*f/n,color=colors[0] if f else colors[1]);ax.text(100*f/n+.4,i,f'{f}/{n}',va='center',fontsize=8)
    ax.set_xlim(0,25);ax.set_xlabel('Unique stored failures (%)');ax.set_title(cond.replace('_',' ').capitalize())
axs[0].set_yticks(range(6),fl);axs[0].invert_yaxis();fig.tight_layout();save(fig,'04_precision_followup')

fig,axs=plt.subplots(1,2,figsize=(9,4))
for ax,dim in zip(axs,[64,256]):
    for m,col in zip(['direct','expanded','center_after'],colors):
        a=[r for r in selected('float32',m,'offset') if int(r['dimension'])==dim]
        xs=sorted({int(r['offset_exponent']) for r in a})
        ys=[max(float(r['absolute_error_max']) for r in a if int(r['offset_exponent'])==x) for x in xs]
        ax.plot(xs,ys,'o-',label=names[m],color=col,markersize=4)
    ax.set_yscale('symlog',linthresh=1e-7);ax.grid(alpha=.2);ax.set_title(f'{dim} dimensions')
    ax.set_xlabel('Offset exponent a');ax.set_ylabel('Maximum absolute squared-distance error')
axs[0].legend(fontsize=8);fig.tight_layout();save(fig,'05_distance_error')

scene=json.loads((ROOT/'visualizer/scenarios.js').read_text().split('=',1)[1].strip().rstrip(';'))
fig,axs=plt.subplots(1,3,figsize=(10,3.5),sharey=True)
demo=[]
for ax,ex,title in zip(axs,[0,12,30],['Ordinary scale','Cancellation','Input collapse']):
    c=next(x for x in scene['cases'] if x['offset_exponent']==ex)
    for i,(key,label,col) in enumerate([('direct32','Direct',colors[1]),('expanded32','Expanded',colors[0]),('centered_expanded32','Centered',colors[2])]):
        vals=c['modes'][key]['squared_distances']
        ax.plot(range(6),vals,'o-',label=label,color=col,markersize=4)
        demo.append({'offset_exponent':ex,'method':key,'distances':vals,'selected':c['modes'][key]['selected_id']})
    ax.set_xticks(range(6));ax.set_xlabel('Candidate ID');ax.set_title(title);ax.grid(alpha=.2)
axs[0].set_ylabel('Computed squared distance');axs[0].legend(fontsize=8)
fig.tight_layout();save(fig,'06_demo_distances')

# Machine-readable exhibit values, with hashes tying the analysis to raw input files.
inputs=[MAIN/'measurements.csv',MAIN/'storage.csv',MAIN/'hamming.csv',FOLLOW/'measurements.csv',ROOT/'visualizer/scenarios.js']
manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
(HERE/'tables/source_hashes.json').write_text(json.dumps(manifest,indent=2)+'\n')
with (HERE/'tables/offset_counts.csv').open('w') as f:
    w=csv.writer(f, lineterminator='\n');w.writerow(['dtype','dimension','method','offset_exponent','failures','unique_queries']);w.writerows(offset_data)
with (HERE/'tables/overall_counts.csv').open('w') as f:
    w=csv.writer(f, lineterminator='\n');w.writerow(['dtype','method','queries','unique_queries','unique_failures','ideal_failures'])
    for g in summary['distance_groups']:
        a=selected(g['dtype'],g['method'])
        assert failures(a)==g['unique_stored_failures'] and unique(a)==g['unique_stored_queries']
        assert ideal(a)==g['tie_aware_ideal_failures']
        w.writerow([g['dtype'],g['method'],len(a),unique(a),failures(a),ideal(a)])
(HERE/'tables/demo_values.json').write_text(json.dumps(demo,indent=2)+'\n')
with (HERE/'tables/family_counts.csv').open('w') as f:
    w=csv.writer(f, lineterminator='\n');w.writerow(['family','method','queries','unique_queries','unique_failures','ideal_failures'])
    for family in families:
        for method in ['direct','expanded','center_after','center_before']:
            a=selected('float32',method,family)
            w.writerow([family,method,len(a),unique(a),failures(a),ideal(a)])
follow_summary=json.loads((ROOT/'benchmarks/centered-precision-followup-2026-11-27/summary.json').read_text())
with (HERE/'tables/followup_counts.csv').open('w') as f:
    w=csv.writer(f, lineterminator='\n');w.writerow(['condition','method','queries','unique_queries','unique_failures','ideal_failures'])
    for g in follow_summary:
        a=[r for r in follow if r['condition']==g['condition'] and r['method']==g['method']]
        assert (len(a),unique(a),failures(a),ideal(a)) == (g['queries'],g['unique_queries'],g['unique_failures'],g['ideal_failures'])
        w.writerow([g['condition'],g['method'],len(a),unique(a),failures(a),ideal(a)])
hamming=read(MAIN/'hamming.csv')
assert len(hamming)==96 and all(r['exact_distance_agreement']=='True' and r['correct_nearest']=='True' for r in hamming)
assert len(rows)==30720 and len(follow)==2304
print(f'Generated six figures in PDF and PNG; checked {len(rows):,} main and {len(follow):,} follow-up rows.')
