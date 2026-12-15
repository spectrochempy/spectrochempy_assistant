# SpectroChemPy Assistant — démarrage

L’interface graphique est désormais le Desktop Electron. Le configurateur Tk
séparé et ses anciens installateurs ne font plus partie de cette version.

Choisis le fichier qui correspond à ton système et à ton processeur dans la
version publiée. La bêta 2 propose un `.deb` pour Ubuntu 24.04 x64, un `.exe`
pour Windows x64 et deux `.dmg` pour Mac Intel ou Apple Silicon. La version en
développement ajoute un RPM pour Fedora x64, un `.deb` pour Ubuntu ARM64 et
un `.exe` pour Windows 11 ARM64. Ouvre **SpectroChemPy Assistant** depuis
le menu des applications.
Sous Linux x64, si la version propose une AppImage, enregistre-la dans un dossier
permanent, autorise son exécution dans les propriétés du fichier et ouvre-la
directement. Pour une mise à jour, sélectionne **Show AppImage in folder**,
déplace le nouveau fichier, puis quitte l’Assistant avant de le lancer.

Dans Home, **Workspaces…** permet de choisir ou de créer un environnement scientifique,
**Settings…** donne accès aux versions, plugins, préférences et points de restauration,
et **New study** / **Open study…** ouvrent les études.

Le wheel Python conserve les outils en ligne de commande et l’extension JupyterLab ;
il n’installe pas Electron. Les commandes historiques `spectrochempy-assistant`
et `spectrochempy-setup`, sans option, ouvrent le Desktop déjà installé. Leurs
options de gestion sans interface restent disponibles via `--help`.
Pour un emplacement personnalisé, `SCPY_ASSISTANT_DESKTOP` désigne l’exécutable
Desktop ou le bundle `.app` sur Mac. Aucune installation Tcl/Tk n’est nécessaire.

Voir le [démarrage rapide](docs/quickstart.md), le [guide actuel de l’application](docs/usage.md)
et les [installateurs et premières ouvertures](docs/desktop-installers.md).
Les notes d’anciennes releases restent des documents historiques propres à ces versions.

## Essayer la bêta 3 avec les données fournies

Une fois l’environnement installé, la démo fonctionne sans IA ni téléchargement
de données. Dans Home, choisis **Preview demo** ou **Example study**, puis
**Copy to my workspace**. Dans JupyterLab seul, choisis **Create FTIR example…**.
Crée l’étude, puis suis les indications du notebook.

Le **Workflow** est le parcours de l’étude. Il peut réunir plusieurs méthodes,
chacune composée d’étapes liées aux cellules. **Edit method…** modifie une seule méthode.

Les méthodes sont repliées à l’ouverture. Clique sur leur nom pour voir
les étapes. Les commandes d’exécution suivent la liste et restent visibles
en bas si la fenêtre est assez haute. Les outils d’édition viennent ensuite.

Les méthodes reconnues sans ambiguïté apparaissent automatiquement, sans
exécuter le code. En cas de chevauchement, ouvre **Review overlapping method**
avant de choisir **Add to workflow**. **Workflow tools** regroupe la
réanalyse, les aperçus, l’historique et la remise à zéro. **Reset workflow…**
suspend la détection automatique pour cette étude. Coche **Automatically
link recognized methods** pour la reprendre.

1. Déplie **PCA analysis** dans **Workflow** et vérifie ses étapes, puis choisis **Run notebook… → Archive and run**.
2. Remplace `n_components=2` par `n_components=3` et confirme **Run remaining cells…**.
3. Ouvre **Fit 1 → Compare PCA runs…**. La troisième composante explique
   environ 4,6 % de la variance des douze spectres simulés. Les deux premiers
   axes peuvent paraître presque identiques. Dans **Study notes**, explique
   si tu garderais la troisième composante et pourquoi.

## Pour aller plus loin avec la galerie

Pour explorer la RMN, choisis **+ New study… → Gallery example** et cherche
**RMN** ou **NMR**. Avec **RMN Bruker**, tu trouveras notamment **Read a Bruker
TopSpin 1D FID**. Installe `spectrochempy-nmr` dans le workspace avant de
lancer cet exemple.

L’Assistant peut relier la lecture, les traitements RMN et les
graphiques même sans appel à `fit()`. Plusieurs opérations d’une cellule
peuvent partager une étape. **Visualization** indique que seuls les tracés de
ce groupe ont été reconnus. Vérifie les liens de chaque étape, en
particulier pour les boucles et les variables réutilisées.

Le lien est facultatif. Pour associer une cellule de code ou une note à une
étape, sélectionne la cellule, puis l’étape et clique sur **Link to this step**.
Un clic dans une cellule liée à une seule étape sélectionne cette étape
pour les prochains essais. Si plusieurs étapes partagent la cellule,
choisis **Show step**. Le passage automatique à la cellule suivante
après exécution conserve l’étape choisie. Un clic sur une cellule sans
lien replie les détails et désélectionne l’étape pour les prochains essais.

Pour organiser plusieurs cellules en une fois, ouvre **Workflow → Organize
notebook…**. Les cellules Python découpables d’au moins huit lignes sont
cochées par défaut. Choisis les cellules à traiter, puis déplie chaque ligne
pour ajuster les séparations et les paragraphes. Le compteur concerne ta
sélection. Les cellules Markdown existantes, protégées ou décochées restent
intactes. Si une cellule contient une erreur de syntaxe, **Organize cell…**
permet de retrouver la ligne concernée.

Pour aérer une cellule Python de plusieurs lignes, sélectionne-la puis
clique sur **Organize cell…** sous les commandes d’exécution. Coche les débuts de
cellule souhaités. Décoche une séparation pour réunir deux blocs. Le texte
proposé apparaît en paragraphes ordinaires. Tu peux le modifier, laisser
un champ vide ou décocher **Add Markdown text**.

- **Cancel** ferme l’aperçu sans changement.
- **Export notebook…** enregistre le notebook réorganisé dans un dossier
  choisi dans JupyterLab. Les données restent en place. Vérifie les chemins relatifs.
- **Apply to notebook** sauvegarde d’abord les cellules, y compris les
  modifications non enregistrées, les sorties et les liens dans `history/`.
  Chaque étape liée pointe ensuite vers toutes les cellules de code obtenues.
- **Workflow → Workflow tools → Notebook history… → Restore previous version** sauvegarde
  les cellules et liens actuels avant de rétablir ceux de la version choisie.
  Les méthodes et étapes doivent encore correspondre. Les paramètres du notebook
  et le noyau restent inchangés. Utilise **Clean run** pour repartir de zéro.

Aucune cellule ne s’exécute. Le découpage efface les anciennes sorties
de la cellule découpée dans le notebook obtenu. Les métadonnées comme les
étiquettes restent sur la première partie. Relance le notebook avant
d’interpréter les résultats.

Dans une étape liée, déplie **Calls in this cell**. Un clic sur un appel
sélectionne ses lignes sans les exécuter. **Definition** mène à la fonction
locale quand elle est identifiable. Dans l’exemple MQMAS, tu peux ainsi
retrouver séparément les ajustements `solo` et `joint`. La liste décrit le
code et certains arguments. Elle ne compte pas les itérations. Un signe
`+` après le nombre d’appels indique une liste tronquée.

Tu peux comparer deux PCA sans IA et sans avoir pensé à **Save to Project…**.
Pour cet exercice, garde les mêmes spectres et le même masque. Seule la
façon de choisir le nombre de composantes va changer.

### Préparer le premier calcul

1. Dans Home du Desktop, choisis **Start from a gallery example…**,
   ouvre **Explore an IR series with PCA**, puis clique sur **Import notebook**.
   Crée l’étude et vérifie son nom dans **Current study**. L’exemple utilise
   le fichier de démonstration `irdata/nh4y-activation.spg`.
2. Dans **Workflow**, déplie la méthode et vérifie les liens créés automatiquement entre
   la lecture, le masque, l’ajustement et les graphiques. Cliquer sur une étape permet de retrouver son code.
   Une même cellule peut contenir plusieurs étapes.
3. Sous les méthodes, choisis **Run notebook…**. Vérifie le code puis confirme avec
   **Archive and run**. Si tu as déjà choisi **Later**, utilise **Clean run…**
   pour repartir du début. Cette commande redémarre le noyau et efface ses variables.
4. Repère `scp.PCA(n_components=0.999)`. Tu demandes de conserver 99,9 %
   de la variance. Sur le graphique **Scree plot**, compte les composantes
   retenues et observe la part de variance expliquée par chacune.

### Changer un paramètre et comparer

1. Dans le notebook, remplace `0.999` par `5` pour imposer cinq composantes.
   Laisse la cellule telle quelle, sans appuyer sur **Maj+Entrée**.
2. Choisis **Run remaining cells…** sous les méthodes. Vérifie que
   l’aperçu comprend l’ajustement et les deux graphiques, puis confirme.
   Le calcul se poursuit jusqu’à la fin du notebook, y compris dans les
   cellules sans lien avec le workflow.
3. Dans **Workflow**, ouvre l’étape **Fit 1**, puis **Compare PCA runs…**.
   Sélectionne les essais `0.999` et `5`. Combien de variance les composantes
   supplémentaires apportent-elles ? Compare aussi les scores sur PC1 et PC2.
   Ce graphique peut rester très semblable, car il ne montre que les deux
   premiers axes.

### Essayer une variante depuis la cellule

Dans une cellule Python de l’étude, la première icône de la barre d’outils
représente une branche. Elle précède le bouton de duplication. Si la place
manque, JupyterLab peut masquer cette barre.

- **Try a variant…** ouvre une copie modifiable du code.
- Après une modification directe, l’icône devient orange. **Run as new variant…**
  propose de relancer la cellule et les suivantes. Vérifie le point de départ
  et confirme pour archiver les deux codes disponibles et lancer le calcul.
- **Compare changes…** surligne la différence. **Restore previous code…**
  permet de revenir à une autre version après vérification. Les sorties et
  le noyau restent inchangés.
- **Variant history…** affiche les autres versions archivées de cette cellule.

La référence en mémoire peut être le code à l’ouverture. Une simple frappe
ne crée aucune archive. Pour comparer les résultats, ouvre **Compare notebook runs…**.

### Qu’est-ce qui a été conservé ?

Chaque nouvelle exécution conserve le texte et l’ordre de toutes les cellules,
même celles qui n’ont pas été exécutées. Seules les cellules exécutées ont
des sorties dans cet essai. Vérifie le contenu sensible avant de lancer un calcul.

Dans **Compare notebook runs…**, lis les changements de gauche à droite.
**Changes only** affiche les ajouts, suppressions, modifications et changements
d’ordre. **Not run here** indique une cellule présente mais non exécutée.
**Copy source** copie une cellule. **Restore as new notebook… → Create copy**
crée un fichier séparé dans le dossier de l’étude avec toutes les sources,
sans sorties, métadonnées ni pièces jointes. Le notebook actif reste intact.

L’historique général et chaque historique PCA gardent au maximum 30 exécutions
et 16 Mo par fichier. Les plus anciennes disparaissent en premier. Pour garder
une exécution, choisis **Save to Project…** avec **Include trial details**.
Vérifie la proposition sous **Keep a notebook run with this trial** ou choisis
une autre exécution avant **Save copies**. La correspondance du code et des
compteurs ne garantit pas l’origine des données. Retrouve la copie dans
**Project → View trial… → Saved notebook run**. Conserve le dossier de l’étude
avec les fichiers de `results/`.

- **Compare notebook runs…**, sous les méthodes, rapproche le code et
  les sorties des cellules exécutées. Dans le notebook actif, **Maj+Entrée**
  enregistre une cellule et **Run All** regroupe les cellules. Décoche
  **Include JupyterLab and MCP runs** pour exclure les exécutions hors
  panneau dans ce navigateur. Les agents ayant accès à l’étude peuvent
  lire le code et les sorties archivés. Cela
  fonctionne aussi pour d’autres analyses. Pour comparer toutes les cellules,
  effectue un **Clean run…** pour chaque variante.
- **Compare PCA runs…**, sous l’ajustement, conserve les affichages des PCA
  reconnues et liées. Si tu utilises **Maj+Entrée**, va jusqu’au dernier
  graphique lié. Exécuter uniquement l’ajustement laisse les anciens graphiques
  à l’écran.
- **Save to Project…** sert à garder des données réutilisables et une observation.
  Pour conserver les scores, ajoute une cellule `scores = pca.scores` après
  les graphiques et exécute-la. Sur l’étape **Fit 1**, choisis **Save to Project…**,
  sélectionne `scores`, donne un nom à l’essai, note ton observation et clique
  sur **Save copies**. Répète ces opérations pour chaque variante avant de
  remplacer le modèle. Si tu n’as gardé que les graphiques, il faudra recalculer
  les scores manquants. Dans **Project → Trial history…**, sélectionne un
  essai, puis **Compare with…** et **Record decision…** pour expliquer ton choix.

### Si le notebook et le panneau semblent en désaccord

- **Code cell 5** désigne la cinquième cellule de code dans le document.
  Le nombre entre crochets, par exemple `[9]`, indique l’ordre d’exécution
  dans le noyau. Les cellules de texte ne comptent pas dans cette numérotation.
- **Executed** indique une trace d’exécution dans le notebook. L’historique PCA se remplit après avoir lié les cellules et relancé le calcul et ses graphiques. Après une
  réouverture, les figures peuvent encore être visibles alors que le noyau
  est vide. En cas de doute, utilise **Clean run…** après avoir sauvegardé
  les variables utiles.
- **Order differs** indique que l’ordre des étapes diffère de celui du code.
  Pour déplacer un tracé entre la lecture et le masque, il faut séparer ces
  deux opérations si elles partagent une cellule. Vérifie la proposition
  **Split cell and reorder…** lorsqu’elle est disponible. Si les cellules sont
  déjà distinctes, utilise **Apply workflow order…**. Relance le calcul après
  la réorganisation.

Le guide complet en anglais est aussi disponible hors ligne dans
**Help → SpectroChemPy Assistant user guide**.
