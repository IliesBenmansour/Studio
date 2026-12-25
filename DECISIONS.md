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
- **Essai TikTok réel** (24 décembre 2026, une seule demande) : TikTok a répondu que @etsi.fidna n'a aucune vidéo. Studio l'avait d'abord classé comme un blocage ; c'est corrigé et la pause de 24 h créée par erreur a été retirée. La lecture de vraies vidéos reste à voir après la première publication.
- **Compte jamais lu** : son nombre de publications s'affiche « – », pas 0.
- **Texte en cours** : copié à chaque frappe dans la fenêtre de Studio, puis effacé dès que le serveur l'a enregistré.
- **Envoi automatique** : coupé par défaut et contrôlé par le serveur. Une confirmation sert une seule fois, expire après 5 minutes et ne vaut plus rien si la publication change. Testé seulement avec de faux serveurs.
- **Envoi interrompu** : si la vidéo a pu partir, la publication passe « à vérifier » et Studio ne recommence jamais seul. Une nouvelle tentative n'est possible qu'après votre vérification, ou après un refus clair du réseau.
- **YouTube** : envoi en privé avec une date de publication, au moins 15 minutes plus tard. Studio vérifie que la connexion est bien celle de la chaîne choisie.
- **Instagram** : seulement les Reels vidéo, publiés tout de suite. La documentation ne décrit l'envoi d'un fichier local qu'avec « Facebook Login ». Les diaporamas demandent une adresse web publique, donc ils restent à programmer à la main.
- **TikTok** : aucun envoi automatique.
- **Voix des vidéos** : ElevenLabs, voix « François Louis », version 1 choisie par vous (25 décembre 2026), à la place de la voix Windows. L'offre gratuite n'autorise pas l'usage commercial. Le début et la fin des morceaux sont mesurés dans le fichier ; la position des mots à l'intérieur est estimée.
- **Bruitages des vidéos** : vagues, chouette, mouettes, vent (grillons et crépitements retirés à votre demande) sont calculés par `videos/lune/sons.py` (aucun enregistrement téléchargé, donc aucune question de droits, et aucune musique). Ils baissent un peu quand la voix parle.
- **Série « Un club de foot pour 1 € »** : club inventé (AS Valbrume), donc aucun logo ni nom réel. Dessins en papier découpé faits pour nous. Le vote se fait en commentaire (A, B ou C), vous comptez les votes et l'épisode suivant suit le choix gagnant.
- **Miniatures** : dans `videos/miniatures`, une image par vidéo, refaites par `python videos/miniatures.py`. L'essentiel tient au centre, car le profil TikTok coupe le haut et le bas.
- **Buteur de l'épisode 1** : si A gagne, le buteur prend le pseudo d'une personne des commentaires, choisie par vous.
- **GitHub** : dépôt privé `IliesBenmansour/Studio`. Les vidéos terminées et les miniatures y sont aussi, à votre demande. Les clés et les données de Studio n'y sont jamais.
