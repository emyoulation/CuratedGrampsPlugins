# Aide hors ligne
Une pression sur **F1** ou un clic sur un bouton **Aide** dans Gramps, et le manuel s'ouvre à la section sur ce que l'on est en train de faire. Tout le manuel de Gramps est sur l'ordinateur même, dans une seule fenêtre, avec une recherche qui couvre toutes les pages.

## Pourquoi un manuel hors ligne ?
Sans lui, les boutons d'aide de Gramps ouvrent des pages du wiki, sur le site `gramps-project.org`. Cela marche assez bien, tant que l'ordinateur est en ligne et que le site l'est aussi. Chaque clic attend le site, et laisse un onglet de plus dans le navigateur.

Le manuel hors ligne offre la même aide sous une forme plus facile à utiliser :
- **F1 sait où l'on est.** Dans Gramps, F1 ouvre normalement la première page du manuel, et il faut trouver soi-même la bonne section parmi 500 pages. Ici, F1 regarde ce qui est actif à l'écran : une vue, un Gramplet, un rapport, un outil ou une autre fenêtre. Le manuel s'ouvre alors à la section sur ce sujet. Les boutons **Aide** font de même.
- **Pas d'attente.** Le site est parfois surchargé. Ses pages s'ouvrent alors lentement, ou pas du tout. Un manuel sur l'ordinateur même est toujours là.
- **Une seule fenêtre, pas une rangée d'onglets.** Le manuel vient au premier plan quand il faut de l'aide. La touche **Échap** ramène au même endroit dans Gramps.
- **Une recherche qui reste dans le sujet.** Le wiki a des milliers de pages, dans de nombreuses langues et pour de nombreuses versions de Gramps, et une recherche peut y trouver n'importe laquelle. La recherche hors ligne porte sur un seul livre, dans une seule langue, pour une seule version. Les résultats apparaissent pendant la saisie, et **Tab** passe de l'un à l'autre.
- **Il marche partout.** Aux archives, dans le train, ou là où la connexion est mauvaise.

Pour l'obtenir, il suffit d'un bouton, une seule fois. Le wiki reste disponible : un sujet absent du manuel s'y ouvre toujours, et le wiki a les révisions les plus récentes et davantage de langues. Un seul choix dans le menu Aide ramène toute l'aide au wiki, à tout moment.

## Installer le manuel
Cette partie demande une connexion à Internet. Les images de ce guide montrent Gramps en anglais.

1. Choisir **Aide -> Extensions recommandées**.
2. Cliquer sur le premier bouton **Installer**. Il télécharge ensemble le manuel et une petite bibliothèque PDF : 29 Mo en anglais, ou 34 Mo en allemand. La bibliothèque est le module Python libre `pypdfium2`, de `pypi.org`. L'aide hors ligne en a besoin pour afficher le manuel dans Gramps. Si elle n'est pas encore là, la liste indique **Manquant : pypdfium2**. Laisser la souris sur cette ligne pour voir d'où elle vient, et dans quel dossier elle va.
![La fenêtre des extensions recommandées, avec deux boutons d'installation](../../media/recommended.png)
3. Attendre la fin du téléchargement. Pendant ce temps, Gramps reste utilisable, et cette fenêtre peut même être fermée. **Annuler** arrête le téléchargement.
![Le premier téléchargement est en cours, avec un bouton pour annuler et une barre de progression](../../media/installing.png)
4. Le manuel s'ouvre de lui-même, à la section sur le menu Aide. L'aide hors ligne est désormais activée. Il n'est pas nécessaire de redémarrer Gramps.
5. Pour l'aide sur les extensions, cliquer aussi sur le deuxième bouton **Installer**. Il télécharge le manuel des extensions (18 Mo, en anglais). Ce bouton fonctionne une fois le premier manuel installé.

Le manuel arrive dans la langue choisie pour Gramps, s'il a été traduit. Pour l'instant, il existe en anglais et en allemand. Dans les autres langues, c'est le manuel anglais qui est proposé, et la liste le dit avant le téléchargement. Les manuels dans d'autres langues sont à la fin de la liste, une fois le premier installé.

**Ouvrir le manuel**, à côté d'un manuel installé, l'ouvre à nouveau. Le bouton **Aide**, en bas à gauche de la fenêtre, ouvre ce guide.

## Si l'installation échoue
La raison s'affiche dans la couleur des erreurs, sous le texte à côté du bouton **Installer**.

![Un message d'erreur en anglais : Gramps n'a pas pu accéder à Internet](../../media/error.png)

- **Gramps n'a pas pu accéder à Internet** : vérifier la connexion à Internet, et cliquer de nouveau sur **Installer**.
- **Le site web a mis trop de temps à répondre**, ou **a un problème** : le site est surchargé ou en maintenance. Réessayer plus tard.
- **Le site web a envoyé une page web, et non le PDF** : certains réseaux, par exemple dans un hôtel ou une bibliothèque, demandent d'abord de se connecter. Ouvrir une page web quelconque dans le navigateur, se connecter, et cliquer de nouveau sur **Installer**.
- **Gramps n'a pas pu établir de connexion sécurisée** : vérifier la date et l'heure de l'ordinateur.
- **Il n'y a pas assez d'espace sur le disque** : libérer de la place, et réessayer.

Une installation qui échoue n'abîme rien. L'aide ouvre alors le wiki, comme avant.

## Passer du manuel au wiki
**Aide -> Activer l'aide hors ligne** active l'aide hors ligne. Le même élément s'appelle ensuite **Rétablir l'aide du wiki**, et la désactive. Il n'est dans le menu que si la bibliothèque PDF et un manuel sont installés. En attendant, l'aide ouvre le wiki.

Quand l'aide hors ligne est activée :

- **Manuel de l'utilisateur**, **Foire aux questions (FAQ)**, **Raccourcis clavier** et les boutons d'aide ouvrent le manuel à la section sur ce sujet.
- L'aide d'une extension ouvre son chapitre dans le manuel des extensions, si ce manuel est installé et contient un chapitre sur l'extension.
- Un sujet absent des manuels s'ouvre sur le wiki.
- Un bouton d'aide qui affiche le README d'une extension ne change pas.

La fenêtre du manuel offre d'autres moyens de choisir :

![Le menu du hamburger en anglais, avec Help opens en dernier](../../media/helpMenu.png)

- **Wiki** et **PDF**, en bas de la fenêtre, font la même chose.
- **L'aide ouvre**, dans le menu du **hamburger** (le bouton aux trois traits), propose trois choix : **Manuel de l'utilisateur dans Gramps**, **Manuel de l'utilisateur dans** votre logiciel PDF, et **Manuel du wiki dans** votre navigateur web. Le menu affiche les noms de vos logiciels, par exemple Okular et Firefox. Un logiciel PDF s'ouvre à la page de la section si on peut lui indiquer la page, comme à Okular. Les autres, et tous les logiciels sur un Mac, ouvrent le manuel au début.
- **L'aide ouvre** peut aussi être choisi lui-même. L'aide s'ouvre alors tout de suite, à l'endroit coché en dessous. **F1** fait de même.
- **Un clic droit sur une page** permet d'ouvrir cette section sur le wiki, ou ce manuel dans le logiciel PDF, une seule fois. Les boutons d'aide ne changent pas.

Avec **Ctrl+F1**, l'aide ouvre de nouveau le manuel dans Gramps. Les réglages enregistrés sont aussi effacés : voir « L'aide avec F1 ».

Certains de ces moyens font la même chose. Ils sont tous là pour découvrir lesquels plaisent le plus. Les avis sont les bienvenus sur le [forum de Gramps](https://gramps.discourse.group/t/3773/26).

## La fenêtre du manuel
La première fois, la fenêtre s'ouvre à 95 % de la taille de l'écran. Ensuite, elle retient sa taille. **F1** dans cette fenêtre revient à la section que l'aide a ouverte. Si la fenêtre y est déjà, **F1** ouvre ce guide à cette section. **F1** encore une fois revient en arrière.

![La fenêtre du manuel en anglais, avec un numéro pour chaque commande](../../media/GUI-numbered.png)

1. **Hamburger** : le bouton aux trois traits. Il choisit le document, sa langue et l'affichage des pages : Défilement, Une page ou Une demi-page. Une demi-page montre des lettres plus grandes : d'abord la moitié supérieure de la page, puis la moitié inférieure. **L'aide ouvre** choisit ce que les boutons d'aide ouvrent : voir « Passer du manuel au wiki ».
2. **Retour** : revient à la vue précédente, avant le dernier saut. Le bouton est à côté du hamburger.
3. **Numéro de page** : saisir un numéro et appuyer sur Entrée pour aller à cette page.
4. **Flèches de page** : vont à la page précédente ou suivante.
5. **Menu des documents** : choisit le manuel de Gramps, le manuel des extensions ou ce guide. Il est au milieu de la ligne sous la barre de titre.
6. **Barre de titre** : affiche le nom du document. C'est la barre de titre habituelle de l'ordinateur.
7. **Zoom arrière** : rend la page plus petite.
8. **Zoom avant** : rend la page plus grande.
9. **Fermer** : ferme la fenêtre. **Échap** fait de même, mais met d'abord fin à une recherche.
10. **Ajuster à la largeur** : rend la page aussi large que la fenêtre.
11. **Résultat affiché** : en vert. Les autres résultats sont en jaune.
12. **Sommaire** : le bouton étroit avec un triangle, au bord gauche. Le sommaire glisse par-dessus la page. Choisir un titre pour y aller.
13. **Page** : laisser la souris sur un lien pour voir où il mène. Un lien vers une page web s'ouvre dans le navigateur. Pour copier du texte, le sélectionner avec la souris, ou double-cliquer sur un mot, puis appuyer sur Ctrl+C. Pour un long passage, cliquer au début, puis maintenir Maj et cliquer à la fin. Un clic droit permet aussi d'ouvrir cette section sur le wiki, ou ce manuel dans le logiciel PDF.
14. **Barre de défilement** : la faire glisser pour parcourir les pages. La molette de la souris fait de même. Un **clic gauche** va directement à cet endroit. **Ctrl** et un clic gauche font défiler par page. Un **clic droit** donne un défilement fluide. Garder le bouton enfoncé pour continuer.
15. **Ouvrir** : ouvre le manuel dans le logiciel PDF de l'ordinateur, par exemple pour imprimer des pages. Il s'ouvre à la page affichée, si on peut indiquer la page à ce logiciel. Quand le choix est sur Wiki, il ouvre la page du wiki. Pour ce guide, c'est la discussion sur le forum de Gramps.
16. **Wiki et PDF** : font passer tous les boutons d'aide du wiki au manuel, et inversement.
17. **Champ de recherche** : montre le texte à chercher. Une saisie n'importe où dans la fenêtre lance une recherche.
18. **Bouton d'effacement** : vide le champ de recherche et met fin à la recherche.
19. **Nombre de résultats** : indique quel résultat est affiché, et combien il y en a.
20. **Flèches de résultat** : vont au résultat précédent ou suivant. **Maj+Tab** et **Tab** font de même.
21. **Liste des résultats** : affiche de nouveau la liste des endroits trouvés.

**Les touches** fonctionnent dès que la fenêtre s'ouvre : **Page précédente**, **Page suivante**, **Début**, **Fin** et les flèches **haut** et **bas** parcourent les pages. La **flèche gauche** revient à la vue précédente. Quand la page est plus large que la fenêtre, elle déplace plutôt la page. **Alt+flèche gauche** revient toujours en arrière.

## Choisir le document et la langue
Le **menu des documents**, au milieu de la ligne sous la barre de titre, contient les documents :
- **Manuel de référence de Gramps** : le manuel de Gramps, en anglais ou en allemand.
- **Manuel de référence des extensions de Gramps** : le manuel des extensions, en anglais.
- **Aide hors ligne** : ce guide. Il est dans le menu dès qu'il a été ouvert une fois dans cette fenêtre.

Le **hamburger**, le bouton aux trois traits, contient les mêmes documents, et les langues du document choisi. L'anglais en fait toujours partie. La fenêtre reste à la même section quand la langue change.

Quand le document est dans une autre langue que celle choisie pour Gramps, un drapeau pour cette langue apparaît à gauche du titre. Un clic sur le drapeau revient à la langue de Gramps, ou à l'anglais, à la même section.

Un document marqué « (non téléchargé) » peut aussi être choisi. La fenêtre montre alors un bouton pour le télécharger.

## L'aide avec F1
**Dans un Gramplet** : Cliquer dans un Gramplet et appuyer sur **F1**. La page d'aide indiquée pour ce Gramplet s'ouvre. Cela marche dans le tableau de bord, dans une barre latérale ou inférieure, et dans un Gramplet qui a sa propre fenêtre.

Si le Gramplet a un README, et si l'extension Markdown Utils est installée, F1 affiche ce README.

**Dans un rapport ou un outil** : appuyer sur **F1** dans sa fenêtre. Le manuel s'ouvre à la section sur ce rapport ou cet outil. Pour une extension, c'est son chapitre dans le manuel des extensions qui s'ouvre. S'il n'y a pas de tel chapitre, c'est le README ou la page d'aide de l'extension. Dans les fenêtres de sélection des rapports et des outils, F1 concerne l'élément sélectionné.

**Les boutons Wiki** : dans les fenêtres de sélection des rapports et des outils, le gestionnaire d'extensions et Addon Marketplace, le bouton **Wiki** ouvre le manuel de la même façon, à la section ou au chapitre sur l'élément choisi. Une extension sans chapitre ouvre son README ou sa page web.

**Dans toute autre fenêtre avec un bouton Aide**, comme celle des arbres familiaux : **F1** fait la même chose que ce bouton.

**Dans une vue**, comme celle des individus groupés ou de l'arbre des ancêtres : quand aucun Gramplet n'est actif, **F1** ouvre le manuel à la section sur cette vue. Pour la vue d'une extension, c'est l'aide de cette extension qui s'ouvre. L'entrée du manuel dans le menu **Aide** ouvre le manuel lui-même, comme avant.

**Dans le tableau de bord**, sans arbre familial ou avec un arbre vide : quand aucun Gramplet n'est actif, **F1** ouvre la section sur le choix d'un arbre familial.

**Dans la fenêtre du manuel** : **F1** revient à la section que l'aide a ouverte. Si la fenêtre y est déjà, **F1** ouvre ce guide, et **F1** encore une fois revient en arrière. Quand l'aide ouvre le wiki ou un logiciel PDF, **F1** ferme la fenêtre et y ouvre l'aide.

**Quand l'aide ouvre le wiki** : **F1** regarde l'écran de la même façon, et ouvre la page du wiki sur ce sujet.

**Ctrl+F1** ouvre la même aide que F1, mais efface d'abord les réglages enregistrés : la taille de la fenêtre, l'affichage des pages, la langue, et le choix entre le manuel et le wiki. Cela permet de repartir de zéro.

**Sur un Mac**, **Commande+?** fait la même chose que F1. La touche F1 elle-même règle souvent la luminosité de l'écran. Maintenir alors **Fn** (la touche avec le globe) et appuyer sur **F1**. Ou bien, dans Réglages Système, sous Clavier -> Raccourcis clavier -> Touches de fonction, activer l'utilisation de F1, F2, etc. comme touches de fonction standard.

## Chercher dans le manuel
Il suffit de taper pour lancer une recherche. Le texte apparaît dans le champ **Chercher dans le manuel**, et les résultats s'affichent aussitôt, les titres d'abord. Les majuscules et les accents ne comptent pas. Dans le manuel anglais, chercher des mots anglais.

- **Plusieurs mots** : d'abord les endroits où ils se suivent, puis les pages qui les contiennent tous.
- **Un terme du glossaire de Gramps** : son explication est en haut de la liste.
- **Une expression entre guillemets droits** : seulement cette expression exacte. `"family tree"` trouve aussi « family trees ». Avec une espace à la fin, `"family tree "` ne le trouve pas.
- **Cliquer sur un endroit** pour y aller. Le bouton **Liste des résultats** affiche de nouveau la liste.
- **Tab** va au résultat suivant, et **Maj+Tab** au précédent. **Échap** met fin à la recherche.
- **L'adresse d'une page du manuel sur le wiki** : la coller, et appuyer sur Entrée. Cette page s'ouvre dans le manuel.

## Garder le manuel dans la fenêtre de Gramps
Ajouter le Gramplet **Aide hors ligne** à une barre latérale, à une barre inférieure ou au tableau de bord. Il a les mêmes commandes que la fenêtre du manuel, sans la barre de titre ni **Fermer**.

## Manuels plus récents
Une mise à jour de cette extension peut contenir une liste de manuels plus récents. Rien n'est téléchargé avant un clic sur un bouton. Un fichier qui ne correspond pas exactement à celui de la liste est refusé.

Ce fichier a été écrit par Claude (Anthropic). La traduction est une ébauche. Les améliorations sont les bienvenues.
