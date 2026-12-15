# Récupération logicielle sous Windows

## Incident du 14 décembre 2026

Le contrôleur avait arrêté JupyterLab et ses noyaux, récupéré le commit NMR
`27ba73d03309f41b966c1a63a3a2ab0801775f1b`, construit la roue 0.8.0rc2 et terminé
la simulation uv. La dernière étape annoncée avant l’échec était la création du
point de restauration. Le redémarrage de JupyterLab a été suivi d’une erreur
dans les réglages Desktop. L’opération Win32 en cause, son code et les
longueurs des chemins de cette opération restent inconnus.

Dans l’ancien code, ce message suivait le contrôle d’espace disponible et
la création du dossier temporaire. La copie, le calcul des empreintes,
l’écriture du manifeste et le renommage définitif restaient à faire. La
copie utilisait `shutil.copytree` avec des chemins ordinaires et ajoutait
52 caractères au chemin de destination. La nouvelle zone de préparation en
ajoute 29. Une limite de chemin reste une hypothèse. Un fichier encore ouvert
après la disparition des fichiers d’exécution Jupyter, un point d’analyse
NTFS, les permissions ou un disque rempli pendant la copie restent possibles.
L’audit a confirmé deux défauts indépendants. Une erreur de nettoyage pouvait
remplacer l’exception initiale. La mise à jour scientifique libérait son
verrou avant de demander la restauration automatique.

## Correctif et format des sauvegardes

- Le contrôleur normalise les chemins absolus, y compris UNC, avant de les
  préfixer pour les opérations disque. Les chemins enregistrés et les
  identifiants publics restent au format habituel. Les espaces de préparation
  des sauvegardes et restaurations utilisent des noms plus courts.
- La copie inspecte les entrées avant de descendre dans les répertoires. Les
  fichiers avec des liens physiques sont copiés indépendamment. Les
  jonctions et les autres points d’analyse sont refusés. Les liens
  symboliques relatifs vers des fichiers internes sont conservés. Une
  installation POSIX peut également conserver le lien Python standard vers
  l’interpréteur de base. Les liens pendants ou externes hors de cette
  exception et les liens symboliques de répertoire Windows sont refusés.
- Les manifestes v1 valides peuvent être restaurés à leur emplacement
  d’origine, après vérification de leur contenu. Les nouvelles sauvegardes
  ajoutent un inventaire facultatif des répertoires, y compris les
  répertoires vides. Les sauvegardes anciennes restent soumises aux contrôles
  d’identité, de composants autorisés et de sûreté des liens.
- Le journal sur disque est créé avant la première mutation. Le même verrou
  couvre la mise à jour et sa restauration automatique. Une interruption
  laisse les copies disponibles et bloque les nouvelles mutations avec une
  instruction de conservation des fichiers. Les opérations de lecture qui
  nécessitent de lancer l’environnement passent par les contrôles Desktop.
- Le journal Desktop enregistre l’opération, le type d’exception, les codes
  `winerror` et `errno` et les longueurs des chemins. Il exclut les noms de
  fichiers et le texte brut de ces exceptions. La vérification Windows
  attend la fin des processus Python reconnaissables de l’espace de travail.
  Elle utilise la liste des processus et ne termine aucun processus.

## Reproduction native

Exécuter depuis le checkout Assistant, dans un environnement de test Windows
Python 3.13, sur un volume NTFS jetable. Le répertoire de base des tests doit
être assez court pour que le test puisse créer un chemin source de 250
caractères. Pour qualifier la stratégie désactivée, utiliser une VM isolée
configurée avec cette stratégie avant de démarrer le processus Python.

```powershell
python --version
[System.Environment]::OSVersion.Version
Get-ItemPropertyValue 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' LongPathsEnabled
python -m pip install -e '.[test]'
python -m pytest -q -rs -s tests/test_recovery_windows.py tests/test_recovery.py tests/test_scientific_updates.py tests/test_restart.py
```

Le test natif rejoue d’abord la copie d’origine avec des sources de 250 et
320 caractères. Il imprime les longueurs, le résultat de cette copie et les
erreurs disponibles. La copie corrigée vérifie ensuite le contenu et restaure
le fichier. Les autres cas natifs ouvrent un descripteur Win32 qui interdit
le partage, créent des jonctions NTFS et contrôlent les processus d’un
véritable environnement uv. Les cas de liens symboliques indiquent si
Windows refuse leur création. L’essai UNC vérifie la normalisation sur tous
les systèmes. Un partage SMB réel relève d’un essai supplémentaire.

Le job CI léger lance ces tests sur Windows et macOS. Le job Linux existant
exécute l’ensemble de la suite. La stratégie Windows réelle est imprimée
dans le journal du job. Un succès avec `LongPathsEnabled=1` qualifie la copie
sur cette configuration uniquement.

## Essai scientifique opt-in

Sélectionner deux versions distinctes du plugin. Les versions installées
sont inventoriées avant et après l’essai. Pour rejouer la cible historique,
mettre la roue produite à partir du commit consigné dans un dossier de roues
et définir `UV_FIND_LINKS`. Des contraintes uv additionnelles permettent de
rejouer une combinaison historique de dépendances.

```powershell
$env:UV_FIND_LINKS = 'C:\recovery-test\wheels'
$env:SCPY_RECOVERY_NMR_BASELINE = '0.7.0'
$env:SCPY_RECOVERY_NMR_TARGET = '0.8.0rc2'
$env:SCPY_RECOVERY_NMRGLUE_TARGET = '1.6.3'
python -m pytest -q -s tests/test_recovery_profile.py --basetemp C:\recovery-test\historical
```

Le dossier de roues peut être préparé à partir d’un clone local contenant
le commit. La version utilisée pour cet essai correspond au nom de la roue
historique signalée.

```powershell
$archive = 'C:\recovery-test\nmr-27ba73d.zip'
git -C C:\src\spectrochempy_nmr archive --format=zip -o $archive 27ba73d03309f41b966c1a63a3a2ab0801775f1b
Expand-Archive -LiteralPath $archive -DestinationPath C:\recovery-test\nmr-source
$env:SETUPTOOLS_SCM_PRETEND_VERSION_FOR_SPECTROCHEMPY_NMR = '0.8.0rc2'
uv --no-config build --wheel --out-dir C:\recovery-test\wheels C:\recovery-test\nmr-source
Remove-Item Env:SETUPTOOLS_SCM_PRETEND_VERSION_FOR_SPECTROCHEMPY_NMR
```

Pour un second passage, utiliser NMR 0.6.0 comme point de départ et 0.7.0,
la version proposée par le profil Assistant, comme cible. Enlever
`SCPY_RECOVERY_NMRGLUE_TARGET` si la version du fournisseur est laissée au
résolveur. L’option `SCPY_RECOVERY_CORE` remplace la version de Core fixée dans
le profil. Utiliser un autre répertoire `--basetemp`. L’essai installe le profil
de base versionné, ouvre un vrai noyau Jupyter avec des données synthétiques,
et utilise le chemin normal de mise à jour scientifique. Il force ensuite
un échec après avoir constaté l’installation de la nouvelle version, vérifie
la restauration, recommence la mise à jour et restaure avec uv hors ligne.
L’environnement, les versions et les fichiers utilisateur sont comparés.

## Résultats locaux

Sur macOS 26.7.3 Intel, avec Python 3.13.1 pour le contrôleur, quatre
régressions échouaient sur la version de départ et réussissent dans le
correctif. Elles couvrent l’erreur primaire masquée par le nettoyage, le
parent symbolique d’un fichier géré, la copie préparée corrompue et la
libération du verrou après échec de nettoyage. La suite ciblée a réussi
181 tests, avec 14 cas exclus sur cet hôte ou sur cette configuration. La
suite Desktop Node a réussi ses 125 tests. Une exécution plus large de la
suite Python avec un environnement de dépendances réutilisé a donné
696 succès et 20 échecs dans les scénarios MCP et standalone. La suite
complète reste à qualifier dans un environnement de test propre.

Les deux scénarios ont réussi sur Python uv 3.13.18, Core 1.4.0,
JupyterLab 4.6.7 et nmrglue-ng 1.6.3. Le profil courant a testé le passage
NMR 0.6.0 vers 0.7.0. Le scénario historique a testé le passage de 0.7.0
vers la roue 0.8.0rc2 reconstruite à partir du commit consigné. Dans les deux
cas, après l’échec injecté, les 115 paquets restaurés étaient cohérents.
Après la seconde mise à jour, la restauration hors ligne a retrouvé les
versions et les empreintes initiales. Le noyau Python 3.13 a exécuté une
cellule et les fichiers utilisateur synthétiques ont conservé leurs octets.
Les essais Intel ont utilisé des roues locales pour les dépendances natives
et ont contraint `turbohtml` à 1.16.5.

## Corrections issues de la première revue

- Après une interruption livrée juste après un renommage, la compensation
  déduit les déplacements effectifs de l’état du disque. Les états ambigus
  conservent le journal et les copies. Le nettoyage après validation
  produit un diagnostic sans annuler une restauration appliquée.
- Le contrôleur et les raccourcis installés utilisent le même verrou.
  Le lanceur conserve le verrou de démarrage jusqu’à ce que le serveur soit
  joignable ou que le processus se termine. Pour un espace assistant ancien,
  ouvrir et fermer JupyterLab depuis l’Assistant mis à jour permet de
  migrer le lanceur fourni. Un lanceur actif personnalisé nécessite
  d’appliquer la protection avant une opération logicielle. La restauration
  d’un ancien instantané vérifie l’ancien lanceur et conserve le lanceur
  protégé à son emplacement. Les octets de l’ancien lanceur restent dans
  l’instantané.
- Les métadonnées remplacées par une opération logicielle sont préparées
  dans un fichier neuf, puis remplacées par renommage. Un lien physique
  entre une métadonnée et un fichier utilisateur ne propage plus
  l’écriture. Les commandes de lancement et de restauration consultent le
  journal avant de lire le marqueur d’installation.

## Corrections issues de la deuxième revue

- Les fichiers de contraintes sont remplacés à partir d’un nouveau fichier,
  y compris avant la simulation uv. Les journaux d’opération refusent les
  liens. Les tests injectent un échec de simulation avec un lien physique
  vers un fichier externe et vérifient que ses octets sont conservés.
- Le contrôleur attend la libération du verrou de démarrage avant de
  déclarer le serveur prêt et de poursuivre un redémarrage multiple.
- Après une restauration automatique vérifiée, le journal est finalisé
  avant le nettoyage. Une interruption du nettoyage laisse remonter
  l’échec initial de mise à jour et l’environnement restauré reste utilisable.

La suite ciblée après ces corrections a obtenu 278 succès et 16 cas ignorés
sur macOS. Les résultats scientifiques ci-dessus concernent le premier
incrément. La réexécution des profils après la revue reste à faire.

## Corrections issues de la troisième revue

Un point valide peut réparer un lanceur actif absent. Le lanceur continue
à surveiller un serveur qui dépasse le délai du contrôleur et libère son
verrou dès que le serveur répond. Les erreurs d’affichage de la progression
ne changent pas le résultat de la restauration et ne masquent pas l’erreur
de mise à jour. La suite ciblée a obtenu 282 succès et 16 cas ignorés.

## Corrections issues de la quatrième revue

Un ancien lanceur reconnu peut être migré hors ligne sous le verrou après
vérification du point de restauration. Le contrôleur vérifie de nouveau
l’arrêt de JupyterLab avant de déplacer l’environnement. Une erreur
d’affichage ne bloque plus la réouverture d’un serveur et l’appelant reçoit
l’erreur initiale de mise à jour. La suite ciblée a obtenu 285 succès et
16 cas ignorés.

## Correction issue de la cinquième revue

La vérification des processus couvre aussi macOS et Linux. Un test macOS
démarre un ancien lanceur au moment de sa migration et retarde la création
du fichier d’exécution Jupyter. Deux tentatives de restauration sont
refusées tant que ce processus est actif, puis la restauration aboutit
après sa sortie. Aucun processus n’est terminé par le contrôleur. La suite
ciblée a obtenu 286 succès et 16 cas ignorés.

## Corrections issues de la sixième revue

La détection POSIX retrouve le répertoire de travail d’un ancien lanceur
démarré par `env/bin/python start.py` quand la liste des processus affiche
le Python de base et un script relatif. Les tests couvrent un démarrage
absolu et un démarrage relatif. Les chemins de migration du lanceur
bénéficient eux aussi du traitement Windows des chemins longs. Un test
natif couvre un chemin de sauvegarde du lanceur au-delà de 260 unités
UTF-16. La suite ciblée a obtenu 287 succès et 17 cas ignorés sur macOS.

## Limites et suites proposées

- Qualifier le job natif sur un runner Windows puis sur une VM NTFS avec les
  chemins longs désactivés. Relever le premier appel défaillant et son code,
  notamment si la copie historique échoue aussi avec une source sous
  260 caractères. Obtenir le diagnostic d’origine avant d’attribuer
  l’incident de terrain à la limite de chemin.
- Ajouter un parcours de reprise guidée qui lit l’inventaire des étapes
  interrompues, distingue un verrou actif d’un ancien verrou, vérifie les
  copies et permet la reprise locale. Le premier incrément bloque l’écriture
  après interruption. Il conserve les fichiers nécessaires à une reprise
  assistée.
- Qualifier les arrêts brutaux et la reprise avec l’application Windows
  installée, ainsi que l’identification des processus Python orphelins dont
  ni l’exécutable ni les arguments ne contiennent le chemin de l’espace de
  travail. Étendre l’essai aux partages SMB et autres points d’analyse.
