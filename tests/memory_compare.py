"""Recompute the final comparison from retained original summaries."""
from pathlib import Path
import json,statistics,sys
root=Path(sys.argv[1])
print('stage,before_stable_MiB,after_stable_MiB,stable_reduction_percent,before_peak_MiB,after_peak_MiB')
for stage in ['idle','open','browse','batch','return']:
 groups=[]
 for label in ['before','after']:
  values=[next(x for x in json.loads((root/f'{label}-{n}/summary.json').read_text()) if x['stage']==stage) for n in (1,2)]
  groups.append((statistics.median(x['stable_private_mib'] for x in values),max(x['peak_private_mib'] for x in values)))
 before,after=groups
 print(f'{stage},{before[0]:.2f},{after[0]:.2f},{(1-after[0]/before[0])*100:.1f},{before[1]:.2f},{after[1]:.2f}')
