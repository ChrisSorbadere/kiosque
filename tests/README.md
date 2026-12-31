# Tests de Kiosque

Ouvre l'appli dans un navigateur automatisé avec de faux flux, sans accès à Internet.

```
pip install playwright        # et Chrome ou Chromium, sinon : playwright install chromium
npm install --prefix tests/_tmp axe-core
python3 tests/test_kiosque.py
```

- `OK` / `KO` par contrôle, puis le total. Un seul `KO` donne un code de sortie 1.
- Couvre : flux directs et classement, comparaison, stockage plein, liens piégés, réglages, thème clair/sombre, accessibilité, taille des boutons, hors ligne.
- Ne couvre pas : les vrais flux, l'APK, l'ouverture dans Brave.
- Les captures d'écran vont dans `tests/_tmp/`.
