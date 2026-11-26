import sys
from pathlib import Path

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
ref, now = Path(sys.argv[1]), Path(sys.argv[2])
for f in sorted((ref / "kpi").glob("*.csv")):
    a, b = pd.read_csv(f), pd.read_csv(now / "kpi" / f.name)
    communes = list(a.columns)
    print(f"KPI {f.stem:20} valeurs d'origine identiques : {a.equals(b[communes])}"
          f" | colonnes ajoutées : {[c for c in b.columns if c not in communes] or 'aucune'}")
print("Nouveaux fichiers :", sorted({p.name for p in (now / 'kpi').glob('*.csv')} - {p.name for p in (ref / 'kpi').glob('*.csv')}))
