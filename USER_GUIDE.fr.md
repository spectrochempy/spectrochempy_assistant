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
