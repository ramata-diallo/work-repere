"""Matching V7 (expérimental) : référentiel canonique de compétences, chaîne NLP commune aux offres et aux CV,
index dérivé indépendant de MongoDB et classement explicable. La V6 (`matching.py`) reste le moteur de référence.

Modules : normalisation (texte → jetons), extraction (recherche multi-motifs par arbre de préfixes), referentiel
(construction reproductible), index (couche Parquet dérivée), moteur (classement V7). Méthode : docs/matching_v7.md.
"""
