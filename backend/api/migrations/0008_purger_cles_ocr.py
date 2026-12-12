"""Efface les clés Mistral (OCR) saisies par les utilisateurs (chantier « modal-ia », D6).

L'OCR de l'atelier passe désormais par l'IA du lab (Modal, par oauth-hub) : plus
aucune clé de fournisseur n'est gardée ici. Les lignes de `ocr_key_vault` sont
supprimées AVANT que la migration 0009 ne retire la table, pour qu'aucune clé ne
survive dans une sauvegarde prise entre les deux. Les titulaires sont prévenus à
part pour révoquer leur clé chez Mistral.

Sans retour arrière possible : une clé effacée ne se reconstitue pas (le retour
arrière ne fait rien, la table recréée par 0009 reste vide).
"""
from django.db import migrations


def purger(apps, schema_editor):
    # Suppression directe (aucun signal, aucune cascade) : la valeur chiffrée
    # n'est jamais lue ni déchiffrée.
    apps.get_model('api', 'OcrKeyVault')._base_manager.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0007_dossier'),
    ]

    operations = [
        migrations.RunPython(purger, migrations.RunPython.noop),
    ]
