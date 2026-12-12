"""Passage à l'IA du lab (chantier « modal-ia », I4) — schéma.

`OcrKeyVault` (table `ocr_key_vault`, clé Mistral par utilisateur) : retirée, après
avoir été vidée par 0008. `api.fields` reste : la migration 0006 l'importe.
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0008_purger_cles_ocr'),
    ]

    operations = [
        migrations.DeleteModel(name='OcrKeyVault'),
    ]
