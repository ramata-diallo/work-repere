"""Étape 1 : explorer les datasets avant de coder le nettoyage.

Produit un rapport texte exploration.md dans le dossier des données traitées
(config.PROCESSED_DIR, réglé par WR_PROCESSED_DIR) :
- data/processed/exploration.md pour les données réelles ;
- data/processed/sample/exploration.md pour la démonstration (--sample).
Les deux rapports ne s'écrasent donc pas.

Contenu : volume, colonnes, types, valeurs manquantes, doublons, dates, exemples.
À lancer en premier : c'est la base de la partie 3 du rapport (Données).
"""
import importlib

from common import config, read_raw

# Le module de nettoyage s'appelle 02_nettoyage.py : un nom qui commence par un chiffre
# ne peut pas s'importer avec « import », d'où importlib.
nettoyage = importlib.import_module("02_nettoyage")


def main():
    print("Lecture des fichiers bruts…")
    df = read_raw()   # chaque source est déjà lue, adaptée et renommée séparément

    lines = ["# Exploration des données\n", f"- Lignes : {len(df):,}", f"- Colonnes : {df.shape[1]}",
             f"- Sources : {', '.join(sorted(df['source'].astype(str).unique()))}"]
    lines.append(f"- Lignes brutes strictement identiques : {df.duplicated().sum():,}")

    # Doublons : calculés par les règles réellement appliquées au nettoyage (supprimer_doublons),
    # pas par une règle propre à l'exploration.
    if "titre" in df.columns:
        _, supprimees = nettoyage.nettoyer(df, avec_rapport=True)
        par_regle = supprimees["regle_doublon"].value_counts() if len(supprimees) else {}
        lines.append("- Doublons que le nettoyage supprime (règles de `supprimer_doublons`) :")
        lines.append(f"  - règle 1, même identifiant : {int(par_regle.get('meme_identifiant', 0)):,}")
        lines.append(f"  - règle 2, même offre sur une autre source : "
                     f"{int(par_regle.get('meme_offre_autre_source', 0)):,}")

    absentes, illisibles = nettoyage.diagnostic_dates(df)
    lines.append(f"- Dates absentes dès la source : {int(absentes.sum()):,}")
    lines.append(f"- Dates écrites mais illisibles (devenues vides à la conversion) : {len(illisibles):,}")

    lines += ["\n## Colonnes\n", "| Colonne | Type | % manquant | Valeurs distinctes | Exemple |", "| --- | --- | --- | --- | --- |"]
    for col in df.columns:
        s = df[col]
        example = str(s.dropna().iloc[0])[:40].replace("|", "/") if s.notna().any() else ""
        lines.append(f"| {col} | {s.dtype} | {s.isna().mean():.0%} | {s.nunique():,} | {example} |")

    for col in ["contrat", "ville", "titre"]:
        if col in df.columns:
            lines += [f"\n## Top 10 – {col}\n", df[col].value_counts().head(10).to_markdown()]

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out = config.PROCESSED_DIR / "exploration.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Rapport écrit : {out}")


if __name__ == "__main__":
    main()
