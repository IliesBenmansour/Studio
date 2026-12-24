# Studio

**Ouvrir** : double-cliquez sur « Studio » sur le Bureau. Fermer la fenêtre arrête tout.

**Publier une vidéo**
1. Ouvrez un brouillon, ajoutez la vidéo, écoutez-la, puis cochez « Sans musique ».
2. Choisissez une date et cliquez sur « Marquer comme prête ».
3. Cliquez sur « Programmer sur… » : Studio copie la légende et ouvre le réseau. Retirez toute musique ajoutée par le réseau.
4. Revenez cliquer sur « C'est programmé ».

**Chiffres** : TikTok est lu une fois par jour quand Studio est ouvert. Pour Instagram et YouTube, suivez les guides dans Réglages.

**Sauvegarde** : copiez le dossier `data` quand Studio est fermé. Le fichier `.env` contient vos clés : ne le partagez pas.

**Réparer ou réinstaller** : dans ce dossier, lancez

```powershell
powershell -ExecutionPolicy Bypass -File scripts\installer.ps1
```

Tests : `.venv\Scripts\python -m pytest -q`. Choix faits : `DECISIONS.md`.
