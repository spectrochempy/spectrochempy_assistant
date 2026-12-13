# SpectroChemPy Assistant — démarrage

L’interface graphique est désormais le Desktop Electron. Le configurateur Tk
séparé et ses anciens installateurs ne font plus partie de cette version.

Installe l’application adaptée au système : paquet deb Linux, installateur
Windows ou DMG Mac. Ouvre **SpectroChemPy Assistant** depuis le menu des applications.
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
