# SpectroChemPy Assistant — guide détaillé du prototype

Installateur graphique **facultatif**, indépendant du cœur SpectroChemPy et de
l’ancien Assistant archivé. Il prépare un espace JupyterLab local prêt à ouvrir.
Il ne remplace ni `pip`, ni Conda, ni les procédures actuelles.

## Essayer sous Linux

Ouvrir `dist/SpectroChemPy-Assistant-linux-x86_64.run` depuis le gestionnaire de
fichiers. Si nécessaire, autoriser son exécution dans les propriétés du fichier.
Ou, depuis ce dossier :

```bash
./dist/SpectroChemPy-Assistant-linux-x86_64.run
```

1. Sélectionner **Create a workspace**, puis un **nouveau dossier** ou un dossier
   vide, hors synchronisation cloud.
2. Cliquer sur **Install** pour préparer le socle scientifique.
3. Après installation, le mode **Manage an existing workspace** s’ouvre.
   Au choix, cliquer sur **Install AI connectors...** ou **Install scientific
   plugins...** : chaque bouton ouvre sa propre fenêtre de sélection.
4. Cliquer sur **Open SpectroChemPy Assistant**.

Pour une installation déjà réalisée, sélectionner **Manage an existing workspace**
et son dossier. **Browse...** sélectionne ici le dossier installé lui-même. Un
bilan affiche les versions installées, le nombre de plugins/connecteurs et
l’état de JupyterLab. Le mode **Create a workspace** réserve le choix de version
à une nouvelle installation ; il ne réinstalle pas un espace existant.
Pour utiliser **Save and continue** sur un ancien espace : sauvegarder et
fermer JupyterLab une fois, puis le rouvrir avec **Open SpectroChemPy Assistant** depuis
le nouvel installateur. Le redémarrage
automatique peut arrêter et relancer le JupyterLab de cet espace.

Internet est nécessaire pour télécharger Python et les paquets. Aucun droit
administrateur ni Python préinstallé n’est nécessaire pour le binaire fourni.
Compter environ 650 Mo sans IA et 1,1 Go avec IA dans les essais Linux, avec une
marge supplémentaire pour les téléchargements et le cache. Les quatre connecteurs IA
ajoutent environ **2,4 Go** dans l’essai Linux ; ne sélectionner que ceux utiles.

Le raccourci Linux peut être ajouté au menu des applications. Des lanceurs sont
également créés dans le dossier d’installation. Le bouton **Uninstall...** retire
le logiciel et sa configuration en conservant `workspace/` et les fichiers
personnels ajoutés à la racine. Fermer JupyterLab et les noyaux avant de l’utiliser.

Lors du retrait, la confirmation affiche le **dossier installé exact**. Si vous
utilisez la toute première version française et qu’un sélecteur apparaît,
choisissez `~/SpectroChemPy-Workspace` (ou votre dossier d’installation),
pas le dossier `dist/` qui contient l’installateur.

## Ce qui est installé

- Un Python 3.13 **privé**, téléchargé par le `uv` embarqué, et un environnement
  isolé : aucune modification du Python système, du PATH, du shell ou du registre.
- SpectroChemPy **1.4.0**, JupyterLab **4.6.7**, ipykernel **7.4.0** et les outils
  nécessaires à la vérification des notebooks.
- Un noyau nommé **SpectroChemPy**, sélectionné par défaut et pointant vers le
  même Python que JupyterLab.
- `workspace/Welcome.ipynb`, un exemple de découverte en anglais ; `data/`
  pour les copies des fichiers spectraux ; `AGENTS.md` pour les consignes SCP.
- `workspace/skills/spectrochempy-notebooks/SKILL.md` et son script
  `scripts/check_notebook.py` : inspection riche native, choix de présentation
  et de niveau d’explication, édition par les outils Jupyter MCP disponibles,
  préservation du brut et vérification avant livraison.
- Lors de l’ajout de connecteurs IA : **Jupyter AI 3.2.0**, Jupyternaut et les extensions
  notebook/MCP/collaboration associées. Le dialogue des connecteurs installe
  les agents sélectionnés et adaptateurs ACP privés, ainsi que Node.js si nécessaire.
- Une vérification automatique qui exécute l’exemple dans un **noyau neuf** et
  conserve son résultat dans `checks/Welcome.executed.ipynb`, puis applique le
  vérificateur local en mode strict. Le contrôle automatique ne remplace pas
  l’inspection visuelle ni le jugement scientifique.

Les versions installées sont enregistrées dans `diagnostics.json` et
`requirements-installed.txt`. Les dépendances directes sont fixées dans
`src/scpy_installer/assets/profile.json` ; les dépendances transitives sont
résolues lors de l’installation et consignées ensuite. Ce prototype n’est donc
pas une distribution hors ligne avec un verrouillage complet des dépendances.

L’interface d’installation et le notebook d’accueil sont en **anglais**. Les conversations
IA, les explications des notebooks créés sur demande et leurs légendes suivent la
langue choisie par l’utilisateur. Le style graphique reste celui d’un prototype.

## Version publiée ou développement

Le champ **SpectroChemPy version** propose trois parcours dans un **nouveau
dossier vide** :

- **Published release** : saisir une version exacte, par exemple `1.5.0` dès sa
  publication. La recette par défaut reste `1.4.0`, seule dernière version publiée
  vérifiée sur PyPI le 7 décembre 2026 ; aucune 1.5 n’y était encore disponible.
- **Development (GitHub)** : laisser `master` pour la version courante du dépôt
  officiel, ou saisir une branche, un tag ou un commit complet. L’installateur
  télécharge les sources lui-même et fixe le commit obtenu avant construction.
  Aucun checkout à préparer. Git est utilisé s’il est disponible ; sinon une
  **copie privée est téléchargée automatiquement**, sans droits administrateur.
- **Development sources** : choisir avec **Source folder...** un checkout local
  de SpectroChemPy contenant son `pyproject.toml`. Un paquet roue est construit
  et installé normalement dans le Python privé, sans installation éditable.
  Le même mécanisme fournit Git automatiquement si la construction en a besoin.

Les consignes de notebooks ciblent désormais les workflows **1.5**, tout en
vérifiant l’API du paquet réellement installé. Une branche de préparation 1.5
peut encore déclarer une version de développement issue du tag précédent :
l’installateur affiche et enregistre cette version réelle, sans la renommer 1.5.

Pour le développement, `SOURCE.json` et `diagnostics.json` enregistrent le
checkout, sa révision Git quand disponible, son état modifié, la version de la
roue et son SHA-256. La roue est conservée dans `checks/source-wheels/` avec les
versions installées, pour pouvoir recréer le même environnement. Les changements
ultérieurs du checkout ne modifient pas l’installation. Pour GitHub, le dépôt,
la référence demandée et le commit résolu sont enregistrés aussi. Le téléchargement
est limité au dépôt officiel `spectrochempy/spectrochempy` en HTTPS. Les tags sont
récupérés pour déterminer la version de développement correctement, sans fabriquer
une version publiée. Une référence inexistante ou un téléchargement interrompu
laisse le journal et un état d’installation en échec pour diagnostic. Construire depuis les
sources peut créer les fichiers de travail habituels du backend dans ce checkout.
Cette option n’installe pas tous les extras de développement/documentation.

La copie privée de Git provient des distributions portables
[GitHub Desktop / dugite-native](https://github.com/desktop/dugite-native/releases).
La recette fixe une archive et son SHA-256 pour Linux, Windows et macOS, en x64
ou arm64. Elle est extraite sous `tools/git/` et utilisée seulement dans
l’environnement des processus de l’installateur et de construction. Le PATH du
système, le registre et les configurations Git personnelles restent inchangés.
La configuration Git privée est sous `config/git/`. La version de Git et son
archive sont consignées dans `SOURCE.json`. Le retrait de l’espace enlève cette
copie, tout en conservant les éventuels autres fichiers placés dans `tools/`.
La recette Windows/macOS est fournie mais seul Linux est exécuté ici.

Exemples CLI :

```bash
./dist/SpectroChemPy-Assistant-linux-x86_64.run --install /chemin/espace-1.5 --scp-version 1.5.0 --no-shortcut
./dist/SpectroChemPy-Assistant-linux-x86_64.run --install /chemin/espace-github --scp-github master --no-shortcut
./dist/SpectroChemPy-Assistant-linux-x86_64.run --install /chemin/espace-dev --scp-source /chemin/checkout-spectrochempy --no-shortcut
```

La première commande nécessite que la version soit publiée. Le choix du cœur
ne met pas à niveau un environnement existant sur place.

## Modèles issus des essais de notebooks

Les prochaines installations intègrent les fichiers transférés dans
`Notebook_guidance_for_installer.zip`. Le notebook de bienvenue simplifié
utilise seulement l’import SpectroChemPy dans ses cellules, des chemins relatifs
et une correction sur une copie du spectre brut. Les consignes, complétées d’après la reconstruction documentaire 1.5, demandent à
l’agent de clarifier l’objectif scientifique et les préférences de présentation,
sans imposer un traitement à une demande de simple affichage. Elles couvrent
aussi les avertissements ciblés, la préservation des préférences, les limites
scientifiques, les références vérifiées et la validation prédictive.

Les sorties fournies avec le modèle ne sont pas réutilisées comme résultat
pour une nouvelle installation : la copie de travail démarre sans sorties,
et la vérification produit son propre notebook exécuté dans un noyau neuf.
`AI-CONNECTIONS.md` reste généré pour l’installation et les agents sélectionnés ;
un guide indiquant comment ajouter les agents est présent sans IA.

Ces changements concernent les **prochaines installations**. Les mises à jour
ou ajouts d’extensions ne remplacent pas les consignes, compétences ou notebooks
personnels d’un espace existant.

## Premier usage de l’IA

Pour une installation déjà réalisée : sauvegarder les notebooks, puis ouvrir le **nouveau**
installateur et cliquer sur **Install AI connectors...**. La fenêtre dédiée
permet de sélectionner un ou plusieurs agents, puis de cliquer sur **Install selected**. Indiquer le dossier installé (par exemple
`~/SpectroChemPy-Workspace`). Les notebooks et données sont conservés ; l’ancien
`start.py` est sauvegardé dans `connectors/start.py.before-connectors`.
Relancer ensuite JupyterLab avec son lanceur habituel.

Après installation des connecteurs, **Connect your AI** s’ouvre automatiquement.
Ce guide reste accessible dans le mode gestion avec **Connect your AI...** :

1. Choisir un agent installé.
2. **Sign in...** ouvre un terminal avec le Python et l’agent privés de cet
   espace. Suivre la connexion du fournisseur dans le terminal ou le navigateur.
   Si aucun terminal n’est disponible, **Copy command** permet de copier la
   commande dans **File > New > Terminal** de JupyterLab.
3. **Check local connector** contrôle l’exécutable local, sans appel de modèle.
   Il ne prétend pas vérifier le compte. Sélectionner ensuite cet agent dans
   **Jupyter Chat** et envoyer un premier message pour vérifier l’accès réel ;
   ce message peut consommer le quota du fournisseur.

L’installateur ne lit pas les fichiers d’identifiants et ne collecte aucune
sortie du terminal de connexion. Il ne présente pas un connecteur installé
comme un compte connecté.

Ouvrir aussi `AI-CONNECTIONS.md` dans le dossier des notebooks. Il fournit, pour chaque
agent installé, une commande à copier dans **File > New > Terminal** pour se
connecter avec la version privée de l’agent. Ces commandes fonctionnent aussi
lorsque d’autres versions sont installées sur la machine.

| Connecteur | Connexion proposée |
| --- | --- |
| Codex | Compte ChatGPT via `codex login`, ou configuration API propre à Codex |
| Claude Code | Connexion propre à Claude via `claude auth login` |
| Mistral Vibe | Configuration Mistral via `vibe --setup` |
| OpenCode | Fournisseur au choix via `opencode auth login` |

Après connexion, redémarrer JupyterLab et sélectionner l’agent dans **Jupyter
Chat**. Jupyternaut reste disponible : configurer son fournisseur et sa clé dans
ses réglages, ou utiliser un fournisseur local déjà disponible. Un compte Codex
est utilisé par le connecteur Codex ; il ne remplace pas une clé dans Jupyternaut.
L’installateur ne demande, ne copie et ne préconfigure aucun identifiant.
Les droits d’accès et éventuels frais dépendent du fournisseur et de l’abonnement.

Une première demande possible :

> Lis AGENTS.md, puis aide-moi à analyser le fichier spectral que je viens de
> déposer dans data/. Construis un notebook expliqué en français et exécute-le.

Les demandes et les traitements ne sont pas figés. Le fichier `AGENTS.md` est
fourni comme contexte à faire lire à l’agent ; son chargement automatique par
Jupyternaut n’est pas supposé. Les connecteurs utilisent les personas ACP
fournies par Jupyter AI ; ils ne changent pas les consignes scientifiques de SCP.

La présence de l’interface et le démarrage des extensions sont testés ; aucun
appel à un modèle payant ni traitement généré par Jupyternaut n’est revendiqué
sans connexion d’un fournisseur. Voir les [résultats locaux](VALIDATION.md).

## Plugins scientifiques facultatifs

**Install scientific plugins...** ouvre une fenêtre séparée, avec :

- **Official plugins** : IRIS, NMR, Tensor, Carroucell et PerkinElmer, au choix.
  Les versions de la recette sont fixées dans
  [plugins.json](src/scpy_installer/assets/plugins.json).
- **External plugin** : saisir un nom de paquet PyPI, éventuellement avec
  `==version`, ou utiliser **Choose wheel...** / **Choose folder...** pour un
  fichier `.whl` ou un projet Python local contenant `pyproject.toml`.

Un plugin externe exécute du code Python : sélectionner une source de confiance.
Les projets et roues doivent déclarer l’entrée `spectrochempy.plugins`.
Ce prototype ne prend pas de commande shell, d’URL Git ou d’archive source dans
ce champ. Les projets locaux sont installés normalement, sans mode éditable.

Cliquer sur **Install selected**. Le redémarrage automatique peut relancer
JupyterLab et ses noyaux ; sinon ouvrir l’espace après la modification.
SpectroChemPy découvre automatiquement les plugins. Pour les voir dans un notebook :

```python
import spectrochempy as scp
print(scp.plugins(verbose=True))
```

L’installateur effectue une résolution préalable en conservant **toutes les
versions déjà présentes**, ajoute les dépendances manquantes, vérifie leur
compatibilité et la présence des points d’entrée. Un conflit de versions est
refusé avant l’installation. Le relevé est dans `checks/plugins.json`, les versions
dans `requirements-installed.txt`, le journal dans `logs/plugins.log`.
La découverte confirme l’enregistrement ; elle ne qualifie pas tous les traitements
scientifiques. La vérification finale n’est pas une transaction avec restauration
automatique : un paquet installé mais invalide reste signalé dans le journal.

Cantera est expérimental et Hypercomplex retiré : ils ne figurent pas dans la
sélection officielle. Les plugins s’installent dans le même environnement que le
noyau, sans changer le Python système. Ils sont retirés avec l’environnement lors
de la désinstallation ; les notebooks et données sont conservés.

## Commencer et rouvrir une étude

Dans **Manage an existing workspace**, choisir **New study...**, puis :

1. Donner un titre ; le nom de dossier proposé est affiché avant création.
2. Choisir la langue du notebook et des notes : **English** ou **Français**.
3. Créer un dossier de données vide ou sélectionner **Use an existing data
   folder (no copy)**. Le lien visible dans JupyterLab est proposé par défaut.
4. Garder **Open the study in JupyterLab after creation** pour ouvrir le notebook.
   Un serveur déjà actif de cet espace est réutilisé, sans arrêt des noyaux.

La structure est créée sous `workspace/studies/<nom>/` :

```text
analysis.ipynb       notebook initial, sans traitement ni résultat inventé
STUDY.md             contexte, données, décisions, limites et historique daté
study.json           identité de l’étude et langue
config.local.json    emplacement des données sur cette machine
AGENTS.md            consignes de travail et lien vers la skill du workspace
environment.txt      versions Python des paquets à la création (pas un verrou)
data/                dossier vide ou lien vers les originaux
results/             exports de l’analyse
```

Le notebook commence par charger sa configuration locale et afficher la version
installée de SpectroChemPy. Un exemple de lecture est fourni en Markdown pour
être adapté au vrai fichier ; aucun fichier n’est choisi ou traité
arbitrairement. `STUDY.md` reçoit un historique initial de création ; les
consignes demandent à l’agent d’y ajouter les décisions et vérifications utiles,
sans recopier les conversations. Les méthodes, paramètres et résultats
scientifiques essentiels restent dans le notebook. Les parcours scientifiques
spécialisés seront ajoutés progressivement.

**Open study...** rouvre le dossier sélectionné. Les études existantes ne sont
jamais écrasées : un titre produisant le même nom de dossier est refusé.
L’étude reste dans le workspace et est conservée lors d’une restauration ou
du retrait des logiciels. Aucun nouvel environnement Python n’est installé
pour chaque étude.

Pour les données liées :

- Linux/macOS : lien symbolique ; Windows : jonction pour un dossier local.
  Les essais réels du prototype sont faits sur Linux uniquement.
- Aucun fichier brut n’est copié. Le lien ne rend pas les originaux en lecture
  seule : leurs permissions continuent de s’appliquer aux actions explicites
  de l’utilisateur, du noyau et de l’agent.
- Si le lien est impossible ou si la cible Windows est un partage réseau,
  décocher **Show linked data in the JupyterLab file browser**. Le notebook
  utilise directement le chemin externe ; ce dossier n’apparaît alors pas
  dans l’explorateur Jupyter.
- Le disque ou partage doit rester accessible. Pour transférer l’étude sur
  une autre machine, adapter `data_dir` dans `config.local.json` ou recréer
  le lien `data/`. La configuration locale et `data` sont exclus par le
  `.gitignore` de l’étude ; une archive ZIP doit aussi être préparée sans
  copier les données liées ni divulguer les chemins locaux.
- Les permissions MCP/agent sont distinctes : ajouter le dossier exact aux
  racines permises si le client le demande. Le configurateur n’élargit pas
  silencieusement les accès du client.

La sauvegarde demandée par **Save and continue** avant redémarrage **ne réécrit
pas les documents propres**. Des modifications non enregistrées dans `studies/<nom>/data/`
bloquent ce parcours, pour laisser l’utilisateur les sauvegarder ou les
abandonner manuellement. Cette protection concerne cette sauvegarde automatique,
pas toutes les écritures possibles sur les données. Un ancien serveur doit
être enregistré/fermé puis rouvert depuis le nouvel installateur une fois pour
charger ce pont mis à jour ; sa version est vérifiée avant tout enregistrement
automatique. Les sources restent accessibles selon leurs permissions normales.

En ligne de commande :

```bash
spectrochempy-setup --new-study /chemin/de/espace --study-title "Polymer aging" --study-language en --data-dir /chemin/des/donnees
spectrochempy-setup --open-study /chemin/de/espace --study-folder /chemin/de/espace/workspace/studies/polymer-aging
```

Ajouter `--no-data-link` pour conserver seulement le chemin externe et
`--no-browser` à l’ouverture pour démarrer ou réutiliser le serveur sans
ouvrir de fenêtre de navigateur. Les URL affichées ne contiennent pas le jeton.

## Panneau SpectroChemPy Assistant dans JupyterLab

Le configurateur embarque désormais une extension précompilée qui ajoute le
panneau **SpectroChemPy Assistant** à la barre latérale gauche de JupyterLab.
Le logo et les couleurs suivent l’interface ; aucun Node.js n’est nécessaire
pour l’utilisateur.

Pour l’activer sur une installation existante :

1. Enregistrer son travail et **arrêter le serveur JupyterLab** avec
   **File > Shut Down** ; fermer seulement l’onglet du navigateur ne suffit pas.
2. Ouvrir le nouveau configurateur, sélectionner l’espace installé et utiliser
   **Open SpectroChemPy Assistant**. L’extension locale est mise à jour dans le Python privé.
3. Cliquer sur l’icône de courbe dans la barre gauche. On peut aussi chercher
   **SpectroChemPy Assistant** dans la palette de commandes.

Le panneau propose :

- **New study** : titre, langue EN/FR, dossier de données existant facultatif
  et lien dans l’explorateur. Sans dossier choisi, un `data/` vide est créé.
  Le notebook initial s’ouvre après la création.
- **Your studies** : sélection d’une étude existante ; **Refresh** prend en
  compte les études créées depuis le configurateur. L’étude sélectionnée suit
  aussi le notebook ou les notes activés dans la zone de travail.
- **Open notebook**, **Open study notes** et **Open data folder** : ouvrir les
  documents et les données de l’étude avec les outils habituels de JupyterLab.
  Les notes s’ouvrent dans l’éditeur Markdown et restent modifiables.

Le chemin des données désigne la machine où tourne JupyterLab, ici la machine
locale. Pour un lien indisponible ou un partage réseau Windows, décocher le
lien : la lecture reste possible par chemin externe, mais le bouton du dossier
est désactivé. Les permissions des originaux ne sont pas modifiées.

Le panneau fonctionne dans un espace préparé par ce configurateur. Son API
serveur exige l’authentification Jupyter et les permissions de lecture/écriture
sur les contenus. Les études et documents non reconnus sont ignorés avec un
compteur ; aucune suppression ni substitution de fichiers existants n’est faite.
La logique de création est commune aux deux interfaces, dans `study_files.py`,
embarquée à l’identique dans l’extension. Le premier panneau organise les études ;
les parcours et guides scientifiques seront intégrés progressivement.

## Guides scientifiques dans le panneau

L’onglet **Guides** du panneau regroupe les **24 fiches** du catalogue local :
8 généralistes, 11 RMN et 5 IRIS. Choisir la collection puis la fiche. Les
références restent consultables même si un plugin manque ; son prérequis est
alors indiqué. **Refresh** refait les vérifications dans le Python du workspace
après un changement d’environnement. Les méthodes publiques listées sont
inspectées sans les appeler ; aucun paquet n’est installé implicitement.
Ces vérifications ne qualifient ni tous les formats ni toutes les variantes.

Trois actions sont disponibles :

- **Open guide** ouvre la référence en lecture seule dans la zone de travail,
  avec les consignes communes et les liens documentaires. Le statut indique
  **Sources checked · Not executed in this delivery**. Cela signifie que le
  contenu a été préparé contre des sources, pas que le parcours a été exécuté
  ou scientifiquement validé dans cet environnement.
- **Copy request** copie la demande pour l’agent. Sans copie personnelle, elle
  inclut le contexte du guide et les consignes communes ; dans une étude, elle
  précise aussi son chemin et sa langue. Après adaptation, elle pointe vers
  les fichiers personnalisés de l’étude. Coller cette demande dans le chat de
  l’agent choisi ; le bouton ne contacte aucun modèle. Si le presse-papiers
  automatique est indisponible, un dialogue permet la copie manuelle.
- **Adapt in study** crée une copie modifiable dans l’étude sélectionnée et
  l’ouvre dans l’éditeur. Sans étude sélectionnée, ce bouton est désactivé.
  Si une copie existe déjà, elle est rouverte **sans écraser les modifications**.
  Enregistrer ses changements avec les commandes habituelles de JupyterLab
  avant de copier la demande ; le panneau ne les sauvegarde pas implicitement.

La copie se trouve dans `guides/<identifiant>/` de l’étude :

```text
guide.md       fiche modifiable, avec avertissement sur sa qualification
COMMON.md      consignes communes copiées avec la fiche
source.json    version du catalogue, empreinte de référence, sources et prérequis
```

Les mises à jour du catalogue ne remplacent pas ces copies. `STUDY.md`, les
notebooks et les données ne sont pas modifiés par l’adaptation d’une fiche.
Le catalogue d’origine reste séparé des études. Les liens `latest` restent
évolutifs ; leurs sources figées sont conservées dans la provenance.
La vérification des prérequis vise le Python du serveur/workspace, pas un
éventuel noyau externe configuré à la main. L’agent doit encore contrôler le
noyau réellement utilisé et les choix scientifiques avant toute analyse.

Pour le développement local, le contenu éditorial reste dans le paquet
`workspace-guides` du conteneur. Après modification et régénération là-bas,
mettre à jour le snapshot embarqué avec :

```bash
python scripts/sync_guides.py --source /chemin/vers/workspace-guides
```

Le script vérifie la cohérence du catalogue puis copie les fiches et leur
provenance dans les assets. Reconstruire ensuite le configurateur et sa roue.
Il ne modifie aucune adaptation d’étude existante.

## Revenir avant une mise à jour

Avant chaque **Update selected** d’un plugin ou connecteur, l’installateur
conserve un **point de restauration logiciel vérifié** dans `backups/` de cet
espace. Si la copie ou sa vérification échoue, la mise à jour ne démarre pas.
Un point reste disponible même si la mise à jour échoue ensuite.

Dans le mode gestion, **Restore previous software...** permet de choisir le
point daté voulu. La sauvegarde des notebooks et le redémarrage utilisent le
même parcours protégé que les mises à jour. La restauration remplace les
logiciels, leurs versions et la configuration serveur/activation des extensions.
Elle conserve **tous les notebooks et fichiers de travail**, y compris ceux
créés après la mise à jour, les préférences utilisateur Jupyter et les comptes.
Elle ne rétablit pas les variables des noyaux.

Les copies restent dans cet espace, avec contrôle d’intégrité et d’identité ;
elles ne sont pas portables vers un autre chemin ou une autre machine. Aucun
téléchargement n’est nécessaire pour restaurer les fichiers copiés. Prévoir
la place d’une copie des logiciels par point conservé, et une copie de travail
supplémentaire lors d’une restauration. Les points ne sont pas purgés
silencieusement. Ils ne constituent pas une sauvegarde des données scientifiques
et ne couvrent pas les mises à jour effectuées à la main avec pip/npm.

La copie est préparée avant remplacement et contrôlée par un import du Python
restauré. En cas d’erreur détectée pendant le remplacement ou le contrôle, le
logiciel courant est remis en place ; si cette remise échoue aussi, les copies
de récupération sont conservées et leur chemin est signalé. Une coupure brutale
de la machine pendant le remplacement peut demander une récupération manuelle.
Fermer les terminaux des agents avant restauration, surtout sous Windows.

En ligne de commande, JupyterLab doit être fermé :

```bash
spectrochempy-setup --list-restore-points /chemin/de/espace
spectrochempy-setup --restore-software /chemin/de/espace --restore-point ID --yes
```

## Progression et redémarrage de JupyterLab

Les explications utilisent une police secondaire plus petite. Le bandeau reste
présent sous une forme compacte ; le **statut, la barre et le journal ont une
zone réservée**, y compris dans une fenêtre de 720 × 600. Le formulaire supérieur
peut défiler lorsqu’il ne tient pas dans la hauteur disponible.

**Restart JupyterLab after extension changes** est coché par défaut. Pour les
ajouts, mises à jour et retraits de plugins/connecteurs :

- Si JupyterLab est ouvert, un dialogue demande **un choix explicite à chaque
  opération**, avant tout arrêt ou sauvegarde :
  **Save and continue** demande la sauvegarde et attend la confirmation du navigateur ;
  **I have saved - continue** se fie à votre confirmation et ne demande aucun
  enregistrement ; **Cancel** revient à JupyterLab sans modifier la configuration.
  Échap et la fermeture du dialogue annulent aussi ; Cancel reçoit le focus initial.
- Avec **Save and continue**, seuls les documents modifiés sont enregistrés,
  avec leurs sorties existantes pour les notebooks. Un voile indique la
  sauvegarde et suspend temporairement l’édition. Une erreur, un navigateur
  déconnecté, un conflit, un délai dépassé, un fichier brut modifié ou un noyau
  encore occupé bloque ce parcours. L’arrêt et les modifications sont annulés.
- Avec **I have saved - continue**, aucun pont de sauvegarde ni navigateur actif
  n’est requis. Vérifier soi-même que le travail est enregistré : les éventuelles
  modifications restantes peuvent être perdues lors de l’arrêt des noyaux.
  Les onglets ne sont pas rechargés par le pont de sauvegarde ; le lanceur rouvre
  JupyterLab après les changements.
- Dans les deux cas, l’arrêt gracieux précède les changements, puis JupyterLab
  est relancé sur son port précédent. Le choix n’est pas mémorisé.
  Ce réglage ne désactive pas l’autosauvegarde habituelle de JupyterLab.
- Les variables en mémoire des noyaux ne sont pas sauvegardées : il faudra
  réexécuter les cellules nécessaires dans les nouveaux noyaux.
- Si JupyterLab était fermé, il reste fermé. Les serveurs d’autres espaces ne
  sont pas arrêtés. Seuls les serveurs locaux identifiés dans le runtime de
  cette installation et accessibles par leur jeton sont pris en charge.
- Si l’option est décochée, fermer JupyterLab avant de changer les extensions.
  Un serveur encore actif bloque l’opération. Un arrêt incomplet bloque aussi
  les changements ; aucun processus n’est tué de force.
- En cas d’échec de la modification, l’installateur tente quand même de relancer
  le serveur qu’il a arrêté et signale les erreurs. Cela ne restaure pas
  automatiquement des paquets qui auraient été modifiés partiellement.

Le pont utilisé par **Save and continue** est inclus dans les nouvelles installations, sous forme
d’extensions JupyterLab précompilée et Jupyter Server, dans le Python privé.
**Ancien espace :** enregistrer et fermer JupyterLab manuellement une seule
fois, puis utiliser **Open SpectroChemPy Assistant** du nouvel installateur pour installer
et activer ce pont. Sans pont actif et compatible, **Save and continue** est
refusé ; la confirmation manuelle reste disponible. Aucun Node.js supplémentaire n’est requis pour cette fonction.

Cette automatisation concerne l’interface graphique ; les commandes CLI de
modification gardent leur fonctionnement manuel, JupyterLab fermé au préalable.
Le retrait de l’installation entière ne relance évidemment pas le logiciel.

## Voir, mettre à jour ou retirer une extension

Indiquer le dossier de l’espace installé, puis cliquer sur **Manage installed...**.
Deux onglets montrent les **versions réellement présentes** : **Scientific plugins**
et **AI connectors**, y compris les plugins installés en dehors de l’installateur.
Cliquer sur **Refresh** pour relire l’environnement.

Sélectionner un composant, puis :

- **Update selected** cherche la version disponible sur PyPI/npm. Les autres
  versions du noyau scientifique restent fixées ; un conflit est refusé avant
  installation. Pour un projet local, le dossier d’origine est reconstruit.
  Pour une roue locale, choisir la roue de remplacement du même paquet.
- **Uninstall selected...** retire ce composant après confirmation. Le retrait
  d’un plugin requis par un autre paquet est refusé. Les dépendances partagées,
  notebooks, données et configurations de comptes sont conservés.

La liste est relue automatiquement après une action. L’option de redémarrage
automatique prend en charge le JupyterLab ouvert de cet espace ; sauvegarder
les notebooks avant de confirmer. Les mises à jour d’agents se font dans
leurs emplacements privés. **OpenCode reste en 1.x**, conformément à la contrainte
Jupyter AI 3.2 ; les autres agents utilisent la version publiée disponible.
Node et l’interface Jupyter AI partagés restent présents après le retrait d’un
agent. L’installateur ne se charge pas de déconnecter les comptes personnels.
Les ajouts ultérieurs ne réinstallent pas les versions initiales des agents déjà
mis à jour. Pas de restauration transactionnelle automatique après une erreur.

**Open SpectroChemPy Assistant** affiche immédiatement une fenêtre **Starting JupyterLab...**
et une barre d’activité, puis confirme la disponibilité après une réponse du
nouveau serveur local. Un échec ou un démarrage supérieur à deux minutes affiche
un diagnostic avec le journal `logs/jupyter.log` ; un serveur lent n’est pas tué.
Le bouton est aussi disponible dès l’ouverture de l’installateur si le dossier
renseigné contient une installation reconnue.

Le bandeau reprend le logo de `docs/_static/scpy.png`, l’accroche documentaire
**Turn spectra into understanding.** et sa palette bleu clair, avec une police
plus grande. Le logo est inclus dans le binaire ; aucun téléchargement décoratif
n’est nécessaire.

## Disposition et isolation

```text
SpectroChemPy-Workspace/
  python/                  Python géré privé
  env/                     Paquets et noyau
  tools/git/               Git privé si aucun Git système n’est disponible
  workspace/               Vos notebooks et données, conservés à la désinstallation
  connectors/              Agents optionnels, Node et environnement Mistral privés
  config/                  Réglages Jupyter, IA et SCP propres à cette installation
  checks/                  Notebook exécuté de vérification
  logs/                    Installation et démarrage
  start.py                 Lanceur utilisant le Python privé
  diagnostics.json         Résultats de vérification
  requirements-installed.txt
  Launch SpectroChemPy Assistant.*   Lanceur adapté au système
```

Choisir l’emplacement définitif dès le départ : déplacer l’environnement après
installation invalide les chemins des noyaux et de l’environnement virtuel.
**Install** refuse les dossiers non vides. Les deux boutons d’extensions peuvent compléter une
installation reconnue ; la mise à jour générale du socle scientifique reste différée.
Les connecteurs déjà installés sont indiqués dans le dialogue et conservés lors des ajouts suivants.
Jupyter reste sur `127.0.0.1`, avec son authentification normale activée.

Node.js est téléchargé depuis son site officiel et son empreinte SHA-256 est
comparée au relevé officiel. Les paquets npm restent dans `connectors/npm/` ;
Mistral utilise un environnement Python séparé du noyau scientifique. Les versions
sont fixées dans [connectors.json](src/scpy_installer/assets/connectors.json).
Jupyter AI 3.2 exige OpenCode 1.x : le prototype installe **1.19.6** avec sa propre
configuration, sans remplacer un éventuel OpenCode 2.x personnel. La connexion
OpenCode est donc à effectuer pour cette installation privée. Les autres agents
peuvent réutiliser leurs identifiants utilisateur habituels, selon leur CLI.
La désinstallation retire les logiciels privés ; les connexions stockées par les
agents dans le profil utilisateur ne sont pas supprimées automatiquement.

## Construire sur chaque système

Le même code utilise Tkinter et PyInstaller. **Construire sur le système cible** :
PyInstaller ne produit pas un binaire Windows depuis Linux, ni l’inverse.
Python avec Tkinter doit être disponible sur la machine de construction.
Sur Linux, utiliser un Tk avec **Xft/Fontconfig** pour les polices TrueType et
l’antialiasing. La livraison courante est construite avec `/usr/bin/python3`
(Python 3.14.4, Tk système), dans un environnement de construction privé ; le Tk
Conda employé auparavant n’exposait que les anciennes polices X11 sur cette machine.
Le Python scientifique de destination reste le Python privé 3.13.

```bash
python -m venv .build-env
# Activer .build-env (bin/activate sur Linux/macOS, Scripts/Activate.ps1 sur Windows)
python -m pip install -e ".[build,test]"
python scripts/build.py --work-dir <dossier-temporaire-sur-disque> --output <dossier-dist-absolu>
python -m pytest -c pyproject.toml tests -q
```

Linux produit un `.run`, Windows un `.exe`, macOS une `.app`. Les lanceurs natifs
sont respectivement `.desktop`/`.sh`, `.cmd` et `.command`. Seul Linux x86_64 a
été construit et exécuté ici. Les tests de génération des lanceurs Windows et
macOS ne remplacent pas des essais sur ces systèmes. Le binaire Linux doit
être qualifié sur d’autres distributions, en particulier celles à glibc plus
ancienne ; il n’est pas présenté comme universel.

Pour lancer depuis les sources, installer aussi `uv` dans le même environnement :
`python -m scpy_installer`. Les dépendances scientifiques ne sont pas importées
par l’installateur ; elles vont uniquement dans l’environnement de destination.

Mode sans interface graphique, utile pour les tests :

```bash
./dist/SpectroChemPy-Assistant-linux-x86_64.run --install /chemin/nouveau-dossier --with-ai --no-shortcut
./dist/SpectroChemPy-Assistant-linux-x86_64.run --configure-connectors /chemin/installation --connectors codex claude mistral opencode
./dist/SpectroChemPy-Assistant-linux-x86_64.run --install-plugins /chemin/installation --plugins iris nmr tensor carroucell perkinelmer
./dist/SpectroChemPy-Assistant-linux-x86_64.run --install-plugins /chemin/installation --external-plugin /chemin/plugin.whl
./dist/SpectroChemPy-Assistant-linux-x86_64.run --list-extensions /chemin/installation
./dist/SpectroChemPy-Assistant-linux-x86_64.run --manage-extension /chemin/installation --kind plugins --component spectrochempy-iris --operation update
./dist/SpectroChemPy-Assistant-linux-x86_64.run --manage-extension /chemin/installation --kind connectors --component codex --operation uninstall --yes
./dist/SpectroChemPy-Assistant-linux-x86_64.run --launch /chemin/installation
./dist/SpectroChemPy-Assistant-linux-x86_64.run --uninstall /chemin/installation --yes
```

## Périmètre

Ce premier prototype installe **JupyterLab local**. Colab reste un parcours
hébergé distinct, non intégré à cet installateur. Le cœur SCP est installé ;
les plugins scientifiques spécialisés restent facultatifs et sont ajoutés
à la demande depuis leur dialogue dédié. Pas de publication, signature, auto-mise à jour ou intégration système
administrateur dans cette livraison locale.

Références : [uv/Python](https://docs.astral.sh/uv/guides/install-python/),
[PyInstaller](https://pyinstaller.org/en/stable/operating-mode.html),
[Jupyter AI](https://jupyter-ai.readthedocs.io/en/latest/users/chat/index.html),
[Jupyternaut](https://jupyter-ai.readthedocs.io/en/latest/users/jupyternaut/index.html),
[Codex ACP](https://github.com/agentclientprotocol/codex-acp),
[Claude ACP](https://github.com/agentclientprotocol/claude-agent-acp),
[Mistral Vibe](https://github.com/mistralai/mistral-vibe),
[OpenCode ACP](https://opencode.ai/docs/cli/acp/).

### Reconstruire l’extension JupyterLab (développement seulement)

Les fichiers précompilés sont livrés avec le prototype ; Node.js n’est pas requis
chez l’utilisateur. Après modification du code dans `bridge-frontend/`, avec
Node.js et npm sur le PATH et JupyterLab 4.6.7 dans le Python de construction :

```bash
python scripts/build_save_bridge.py
```

Le script utilise le verrou npm, le builder JupyterLab 4.5.11 (disponible sur
npm) et les métadonnées de JupyterLab 4.6.7. Refaire ensuite le build de
l’installateur. Les extensions navigateur et serveur sont empaquetées ensemble
dans une roue Python locale avec une version dérivée de leur contenu.
