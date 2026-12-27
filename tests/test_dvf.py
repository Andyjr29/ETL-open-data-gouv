"""Régression : adresse entre guillemets au-delà de l'échantillon de détection CSV."""

import gzip

from pipelines import common
from pipelines.datagouv_source import dvf_mutations


def test_quoted_comma_far_in_file(monkeypatch):
    header = (
        "id_mutation,date_mutation,numero_disposition,nature_mutation,valeur_fonciere,"
        "adresse_nom_voie,code_commune,code_departement,id_parcelle,type_local,"
        "surface_reelle_bati,nombre_pieces_principales"
    )
    plain = "m1,2025-06-23,1,Vente,71000,RUE A,44129,44,p1,,,0"
    quoted = 'm2,2025-06-23,1,Vente,71000,"ALL ROSA BONHEUR ,ST GUILLAUME",44129,44,p2,,,0'

    def fake_download(url, target):
        with gzip.open(target, "wt", encoding="utf-8") as handle:
            handle.write("\n".join([header, *[plain] * 60_000, quoted]) + "\n")

    monkeypatch.setattr(common, "download", fake_download)
    rows = [row for table in dvf_mutations(("44",), 2025) for row in table.to_pylist()]

    assert len(rows) == 60_001
    assert rows[-1]["code_commune"] == "44129"
