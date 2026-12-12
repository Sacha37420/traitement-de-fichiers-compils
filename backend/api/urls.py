from django.urls import path
from . import lab_ai, views

urlpatterns = [
    # Collection : liste de mes fichiers (GET) / upload (POST)
    path('fichiers/', views.FichiersView.as_view()),
    # Fichiers partagés avec moi (littéral avant <int:pk>)
    path('fichiers/partages/', views.PartagesAvecMoiView.as_view()),
    # Ressource : détail (GET, propriétaire ou destinataire) / suppression (DELETE, propriétaire)
    path('fichiers/<int:pk>/', views.FichierDetailView.as_view()),
    # Pas de route de téléchargement ici : FichierSerializer.fichier_url pointe
    # désormais directement vers storage (accès direct navigateur → storage,
    # sécurisé par les ShareMember synchronisés dans FichierPartagesView).
    # Partages d'un fichier : ajouter (POST) / retirer (DELETE) — propriétaire uniquement
    path('fichiers/<int:pk>/partages/', views.FichierPartagesView.as_view()),
    # Dossiers : liste / création (GET, POST) ; suppression avec ses fichiers (DELETE)
    path('dossiers/', views.DossiersView.as_view()),
    path('dossiers/<int:pk>/', views.DossierDetailView.as_view()),
    # OCR par l'IA du lab (Modal, compte de l'utilisateur connecté) — multipart, champ « file ».
    # L'ancienne route de saisie de clé `ocr-key/` est retirée (chantier modal-ia, I4).
    path('ocr/', views.OcrView.as_view()),
    # État de l'IA du lab pour l'utilisateur connecté (contrat modal-ia, I3 v7) : le bandeau
    # du frontend l'affiche en tête de l'atelier avant tout appel. Vue commune de lab_ai.py.
    path('ai-status/', lab_ai.status_view),
]
