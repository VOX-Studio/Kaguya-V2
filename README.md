# Kaguya V2

Guide complet pour utiliser Kaguya de A a Z sur Windows 11 (Python 3.10).

Kaguya est une app desktop PySide6 avec:

- chat clavier
- mode `realtime` (placeholder local)
- mode `quality` (memoire SQLite + recherche Wikipedia uniquement)
- audio player (test tone, stop instantane)
- micro live (VAD auto, PTT, partials/final STT, barge-in)
- base voice engine (XTTS optionnel)
- tests `pytest`

## 1) Prerequis

- Windows 11
- Python `3.10.x` (obligatoire, le projet pin `>=3.10,<3.11`)
- PowerShell
- `venv` (inclus avec Python)

Verifier Python:

```powershell
py -3.10 --version
```

## 2) Installation propre (venv)

Depuis la racine du repo:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
```

Optionnel:

- audio plus (PyAudio): `pip install -e ".[audio]"`
- GPU torch: `pip install -e ".[gpu]"`
- voix XTTS (Coqui): `pip install -e ".[voice]"`

Note compat voice:

- l extra `voice` peut ajuster la version de `numpy` selon les contraintes Coqui.

## 3) Verification rapide post-install

```powershell
python -m kaguya.doctor
python -m pytest
```

Ou via script:

```powershell
.\scripts\doctor.ps1
```

## 4) Lancer l application

```powershell
python -m kaguya.ui
```

Smoke test headless:

```powershell
python -m kaguya.ui --offscreen --smoke-test
```

## 5) Tour complet de l UI

Fenetre principale:

- Header:
  - statut (`Listening`, `Thinking`, `Speaking`, `Listening Interrupt`)
  - horloge
- Zone chat:
  - bulles user/assistant
  - selection et copie
  - draft live pendant STT (ligne `(draft) ...`)
- Composer:
  - `Enter` envoie
  - `Shift+Enter` saut de ligne
  - `Ctrl+Enter` envoie (shortcut)
- Footer:
  - `Start` / `Stop`
  - `Play Test Tone` / `Stop Audio`
  - `Mute Mic` / `Mute TTS`
  - mode `Realtime` / `Quality`
- Panneau Microphone:
  - mode capture `VAD Auto` ou `Push-To-Talk`
  - selection device input
  - `Refresh` devices
  - `Calibrate VAD`
  - vu-meter micro
  - touche PTT: `F8` (maintenir pour parler)
- Panneau Voice:
  - style + intensite + test + bench (si stack voice installee)
- Logs:
  - traces runtime en direct

## 6) Raccourcis clavier

- `Ctrl+Enter`: envoyer message
- `Esc`: stop audio immediat
- `Ctrl+M`: mute/unmute micro
- `Ctrl+T`: mute/unmute TTS
- `Ctrl+1`: mode `realtime`
- `Ctrl+2`: mode `quality`
- `F8` maintenu: PTT (quand input mode = `ptt`)

## 7) Workflow recommande (A -> Z)

1. Activer venv.
2. Lancer `python -m kaguya.ui`.
3. Cliquer `Start`.
4. Choisir input mode:
   - `VAD Auto` pour endpoint auto.
   - `Push-To-Talk` pour controle manuel avec `F8`.
5. Faire un test audio:
   - `Play Test Tone`, puis `Stop Audio`.
6. Tester chat clavier:
   - envoyer un message simple.
7. Passer en `Quality` pour memoire + Wikipedia.
8. Tester les commandes memoire (section suivante).
9. Lancer `pytest` pour valider localement.

## 8) Commandes chat supportees

Commandes explicites:

- `liste tes connaissances`
- `montre tes connaissances`
- `qu'est-ce que tu sais sur X`
- `que sais-tu sur X`

Ce que fait Kaguya:

- inventaire: lit la memoire SQLite
- recherche: cherche dans `title/content/tags` de toutes les tables memoire

## 9) Mode Quality (Wikipedia only)

En mode `quality`, Kaguya fait:

1. recherche d abord en memoire locale
2. si manque d info:
   - propose: `Je peux chercher sur Wikipedia. Lancer maintenant ?`
   - ou auto si setting active
3. en cas de recherche, affiche la progression:
   - `je cherche`
   - `je lis`
   - `je résume`
   - `je stocke`
4. stocke le resultat dans `knowledge_items` (source `wikipedia`)

Declenchement explicite Wikipedia:

- `cherche wikipedia tokyo`
- `recherche wikipedia mont fuji`
- `trouve wikipedia marie curie`

Important:

- le mode quality utilise Wikipedia uniquement (pas d autres moteurs).
- une connexion internet est necessaire pour ces recherches.

## 10) Memoire SQLite

Base par defaut:

- `.kaguya/memory.sqlite3`

Schema:

- `facts`
- `preferences`
- `knowledge_items`
- `session_summaries`

Exemple pour activer la recherche Wikipedia automatique:

```powershell
python -c "from kaguya.memory.store import MemoryStore; s=MemoryStore(); s.ensure_schema(); s.upsert_preference(key='auto_wiki_search', value='1')"
```

Desactiver:

```powershell
python -c "from kaguya.memory.store import MemoryStore; s=MemoryStore(); s.ensure_schema(); s.upsert_preference(key='auto_wiki_search', value='0')"
```

## 11) Audio, micro, STT et barge-in

- `Start` demarre la boucle runtime micro.
- VAD:
  - detecte debut/fin parole automatiquement.
- PTT:
  - maintenir `F8` pour enregistrer, relacher pour finaliser.
- Partials:
  - affiche `(draft)` pendant la parole.
- Final:
  - remplace le draft par message user final.
- Barge-in:
  - si Kaguya parle et detecte ta parole, audio stop immediat.

## 12) Voice (optionnel)

Installer:

```powershell
pip install -e ".[voice]"
```

Fichiers speaker XTTS recommandes:

- `voices/xtts/neutral.wav`
- `voices/xtts/happy.wav`
- `voices/xtts/teasing.wav`
- `voices/xtts/serious.wav`
- `voices/xtts/annoyed.wav`

Variables utiles:

```powershell
$env:KAGUYA_XTTS_SPEAKER_DIR = ".\\voices\\xtts"
$env:KAGUYA_XTTS_DEVICE = "cuda"
```

Bench voice:

```powershell
python .\voice_bench\run_bench.py --engine xtts --styles neutral
```

## 13) Commandes utiles (copier-coller)

```powershell
# doctor
python -m kaguya.doctor
python -m kaguya --doctor

# tests
python -m pytest

# UI
python -m kaguya.ui
python -m kaguya.ui --offscreen --smoke-test

# audio demo
python -m kaguya.audio.player_demo
```

## 14) Reproductibilite (lock)

Le projet est pinne dans `pyproject.toml`.
Pour snapshot exact de ton environnement:

```powershell
pip freeze --exclude-editable > requirements.lock
```

## 15) Depannage Windows

- Micro:
  - verifier `Settings > Privacy & security > Microphone`.
- Audio:
  - mettre a jour drivers chipset/audio + Windows Update.
- Permissions:
  - lancer PowerShell admin seulement si necessaire.
- Symlinks:
  - `Developer Mode` utile pour certains workflows.
- Si `pytest` introuvable:
  - utiliser `.\.venv\Scripts\python.exe -m pytest`.
- Si UI ne se lance pas:
  - tester `--offscreen --smoke-test` pour isoler Qt/platform plugin.

## 16) Etat actuel du scope

Inclus:

- fondations Python stables
- UI PySide6
- audio player test tone
- VAD/PTT/partials/final/barge-in
- memoire SQLite + commandes inventaire/recherche
- mode quality Wikipedia-only + stockage memoire

Hors scope du moment:

- STT/TTS production final
- UI web
- reseau autre que Wikipedia en quality mode
