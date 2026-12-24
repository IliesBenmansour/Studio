# Décisions

Choix faits sans vous interrompre, toujours du côté le plus sûr.

- **Projet et comptes** : projet « Et si… ? », comptes TikTok et Instagram @etsi.fidna, en français, vidéos IA. Horaires non donnés : mardi, jeudi et samedi à 18 h (proposés dans la conversation). Tout se change dans les réglages.
- **Les 4 idées choisies** sont ajoutées comme brouillons, avec un texte de voix off à relire. Rien n'est publié.
- **Python** : yt-dlp demande Python 3.11 ou plus, l'ordinateur a 3.10. Python 3.12 est installé dans `.tools/`, dans ce dossier, sans toucher au Python du système. La configuration pip personnelle (un serveur injoignable) est ignorée, pas modifiée.
- **« Sans musique »** se coche sur le fichier. Si le fichier change, la confirmation est annulée. Sans elle, le serveur refuse aussi de choisir une date. Une idée sans fichier n'apparaît pas dans Santé : il n'y a encore rien à confirmer.
- **Déplacer une publication déjà programmée** ne change rien sur le réseau : elle redevient « à programmer » avec un rappel.
- **Vues gagnées** : différence entre deux relevés réels, publication par publication. « Au moins » dès que l'historique ne couvre pas toute la période (tolérance de 26 h, car TikTok est lu une fois par jour). Une valeur inconnue n'est jamais comptée comme zéro.
- **Jours d'avance** : nombre de jours avant le premier horaire habituel sans contenu prêt ou programmé.
- **TikTok** : toute réponse anormale compte comme un blocage, donc pause de 24 h. Un essai raté compte comme le passage du jour. Seules les 60 dernières vidéos sont demandées.
- **TikTok, abonnés** : cette lecture ne donne pas le nombre d'abonnés. On peut le taper à la main.
- **Nombres arrondis** (« 12,3 K ») refusés à l'import : ce ne sont pas des chiffres exacts.
- **Clés API** : elles se collent dans `.env` avec le Bloc-notes, jamais dans la fenêtre de Studio.
- **Démo** : base et fichiers séparés, recréée chaque jour, aucun accès au réseau.
- **Police** Geist fournie avec l'application, rien n'est chargé depuis Internet.
- **Design** : principes relevés chez Linear, Vercel, Raycast, Buffer et Metricool. La page de Stripe n'a pas pu être lue.
