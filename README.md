# L'homme qui écoutait vibrer le monde

Site compagnon du livre écrit pour les 71 ans de Joseph Lardiès, chercheur en vibrations et en acoustique (1986-2021), Noël 2026.

- `dist/index.html` : le livre, lisible sur téléphone.
- `dist/quiz/index.html` : les six jeux du livre (26 questions), avec le score à la fin, et les mots mêlés.

Tout est en HTML et CSS, sans JavaScript.

## Mettre à jour

Le livre imprimé reste la source. Après une modification, régénérer le site :

```sh
BOOK_HTML=/chemin/vers/livre-joseph-lardies.html python3 -I build.py
```

Le script retire les photos privées, extrait les images dans `dist/assets/` et reconstruit le quiz.

## Déploiement

Worker Cloudflare de fichiers statiques (`wrangler.jsonc`), qui sert le dossier `dist` sur joseph.lardies.fr. Déploiement à la main : `npx wrangler deploy`. Le repo est ensuite relié à Workers Builds, qui redéploie à chaque push sur `main`.
