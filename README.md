# Upupup (prototype)

(Anciennement « Nutri-Suivi » : voir « Nom et identité de l'app » plus bas.)

App mobile en Python (Flet) : tu saisis ce que tu manges (aliment + grammes), l'app
additionne ce que tu as ingéré dans la journée (minéraux, vitamines, macronutriments, sucres, sel...) et affiche
un cercle par nutriment suivi, comparé à son repère pour ton profil : un apport à atteindre, un maximum à ne pas
dépasser, ou la simple quantité quand il n'existe pas de repère.

Nécessite **Python 3.11 ou plus** (lecture de `config/config.toml` avec `tomllib`).

## Lancer

```bash
pip install -r requirements.txt
python main.py                # fenêtre bureau
flet run --web main.py        # dans le navigateur
flet run --android main.py    # sur ton téléphone via l'app "Flet" (Play Store / App Store)
flet build apk                # APK autonome (nécessite le SDK Flutter/Android, non testé ici)
pytest                        # tests (dossier tests/, à lancer depuis la racine du projet)
ruff check . && ruff format . # vérifie le code et le remet en forme (pip install ruff ; réglages dans pyproject.toml)
```

## Utilisation

- **Démarrage** : une page de présentation (titre, phrase d'accroche, indicateur de chargement) s'affiche
  brièvement à chaque lancement (durée réglable, `splash_seconds` dans `config/config.toml`). Ensuite :
  - un profil existe déjà -> la page principale s'ouvre directement ;
  - premier lancement, aucun profil enregistré -> un écran de bienvenue invite à créer son profil avant de
    proposer quoi que ce soit d'autre (bouton « Remplir mon profil »).
- **Barre du bas** : cinq onglets (Accueil, Semaine, Recettes, Aliments, Ressources), toujours accessibles une fois le
  profil créé :
  - **Accueil** : la page du jour (cercles, saisie des repas, repas du jour). Sous le titre, les flèches ‹ ›
    passent à la veille / au lendemain, et toucher la date ouvre un calendrier pour aller à n'importe quel jour
    passé (jusqu'à 5 ans, pas dans le futur) : on y ajoute, corrige ou supprime les repas exactement comme
    aujourd'hui, et « Aujourd'hui » ramène au jour même. L'onglet Accueil de la barre du bas rouvre toujours
    aujourd'hui ; le profil et « Ajouter un aliment » ramènent au jour qu'on était en train de modifier ;
  - **Semaine** : un tableau des nutriments suivis (lignes) jour par jour du lundi au dimanche (colonnes). Chaque
    case donne la part de l'apport recommandé atteinte ce jour-là (coche verte = atteint, « – » = rien noté) et
    chaque ligne sa moyenne sur les jours notés. Pour revoir les semaines passées, fais glisser le tableau vers la
    droite (vers la gauche pour revenir), au doigt, à la souris ou au pavé tactile : le tableau suit le geste
    puis se cale sur une semaine entière, du lundi au dimanche (seuls les jours et les cases glissent, la colonne
    des nutriments reste en place). Les flèches en haut font le même glissement.
    Toucher une case remplie ouvre le détail du nutriment pour ce jour-là, comme un cercle de l'accueil (avec un
    bouton « Modifier les repas de ce jour ») ; toucher un jour (en-tête de colonne) ou une case vide « – » ouvre
    l'accueil sur ce jour-là pour ajouter ou modifier ses repas ;
  - **Recettes** : les recettes du catalogue (une trentaine, dans `config/recettes.toml`) et tes recettes perso
    (en orange), classées selon ce qu'elles apportent pour **un ou plusieurs nutriments** choisis avec le bouton
    « Classer par » : un nutriment -> par quantité ; plusieurs -> par la part moyenne de leurs repères couverte
    (chaque nutriment plafonné à 100 %), avec le détail nutriment par nutriment sous chaque recette. Une flèche
    inverse l'ordre (les moins riches d'abord, ex. pour le sel), et un bouton compare « Pour 100 g » ou « Par
    portion » (1 part). Recherche par nom, filtre par catégorie (Plat, Entrée, Soupe...) ou « Mes recettes », filtre
    **« Végétarien »**, et bouton « Ajouter » pour créer une recette ;
  - **Aliments** : tous les aliments, table Ciqual et aliments perso, classés par leur teneur en **un nutriment**
    choisi (« Classer par »), pour 100 g ou pour une portion habituelle, dans un sens ou dans l'autre. Comme ils
    sont nombreux, chaque aliment tient sur **une ligne serrée**, sous un en-tête de colonnes : une pastille de
    couleur (repère atteint, en cours, maximum dépassé...), le nom (coupé par « … » s'il est trop long : la fiche
    le donne en entier), la portion en mode « Portion », la quantité et la part du repère, et la case « comparer ».
    Par défaut, **toute la table Ciqual** est listée (~1500 aliments, ex. la spiruline), mais **un seul aliment
    par famille de variantes**, plus tes aliments perso. La famille est le début du nom, jusqu'à la première
    virgule (« Carotte, crue », « Carotte, cuite »... -> Carotte), ou un des préfixes de `family_prefixes`
    (« Pomme Golden », « Pomme Gala »... -> Pomme). Elle est représentée par ses aliments listés dans
    `config/aliments_courants.csv` (~240 aliments du quotidien, ex. la carotte crue ET cuite), sinon par son
    « (aliment moyen) », sinon par le nom le plus court (hors produits préemballés, appertisés...). Pour qu'une
    autre variante représente sa famille, ajoute sa ligne dans `aliments_courants.csv`. Section `[foods_tab]` de
    `config/config.toml` : `mode` = `"familles"`, `"courants"` (seulement `aliments_courants.csv`), `"moyens"`
    (les « (aliment moyen) », ~160) ou `"tous"` (les ~2900 aliments) ; logique dans `foods_tab.py`. Recherche par nom, filtre
    « Mes aliments », filtre **« Végétarien »**, et bouton « Ajouter » pour créer un aliment. La liste affiche les 50 premiers
    (`list_page_size`), puis « Voir plus » ;
  - **Fiche d'un aliment ou d'une recette** : toucher une ligne l'ouvre : d'où il vient (table Ciqual, catalogue
    de recettes, ou aliment perso), sa recette s'il en a une, ses unités, ses teneurs pour 100 g et pour une
    portion, et combien de fois il a été noté. Pour un aliment ou une recette perso, c'est ici qu'on le **modifie**
    (même formulaire qu'à la création, prérempli ; un renommage est répercuté partout, et de nouvelles teneurs
    mettent à jour les recettes qui l'utilisent) ou qu'on le **supprime** (après confirmation, avec les repas où il
    est noté ; refusé tant qu'une recette l'utilise) ;
  - **Comparer** : dans les onglets Aliments et Recettes, la case à droite de chaque ligne (ou le bouton
    « Comparer » d'une fiche) met l'élément de côté ; un bouton flottant « Comparer (n) » ouvre alors la
    comparaison, jusqu'à 4 éléments (`compare_max_foods`), aliments et recettes mélangés. Une carte par nutriment,
    une barre horizontale par élément : sa longueur est la part du repère, sur la même échelle pour toutes les
    cartes, et la valeur exacte est écrite à droite. Chaque élément a une couleur et une lettre (A, B, C...)
    rappelées devant chaque barre. Un bouton bascule entre « Pour 100 g » et « Par portion ». La sélection est
    gardée tant que l'app reste ouverte ;
  - **Ressources** : des liens utiles (carence en fer, recommandations alimentaires, sources des données) et une
    FAQ dépliable, question par question. Tout ce contenu est dans `config/ressources.toml`.
- **Profil** : l'icône en haut de la page principale ouvre une **fiche en lecture seule** : qui tu es, puis une
  carte par groupe de nutriments avec le repère journalier de chaque nutriment suivi (« 15 mg », « 5 g max » ou
  « sans repère ») — rien n'y est modifiable directement. Le bouton « Modifier » ouvre le formulaire : âge, sexe
  et, pour une femme, sa **situation** (un seul choix) : non réglée, réglée, abondamment réglée, enceinte ou
  allaitement. Les nutriments se choisissent par **pastilles**, dans une carte par groupe (avec sa description) :
  on touche une pastille pour la cocher ou la décocher, chaque carte a son compteur et son bouton « Tout cocher /
  Tout décocher », et un compteur général indique combien sont suivis. Le bouton « Enregistrer » est en haut
  (barre fixe, toujours visible) et en bas ; il ramène à la fiche. Un nouveau profil suit les groupes de
  `default_groups` (minéraux et vitamines) ; la situation proposée est « réglée » entre 12 et 50 ans (réglable
  dans `config.toml`), « non réglée » sinon.
- **Trois sortes de nutriments**, selon leur repère (réglé dans `config.toml`) :
  - *à atteindre* (fer, protéines, fibres, eau...) : orange tant que l'apport recommandé n'est pas atteint, vert
    ensuite (avec une coche dans l'onglet Semaine) ;
  - *à limiter* (sucres, sel, alcool) : bleu-vert tant que le maximum n'est pas dépassé, rouge au-delà ;
  - *sans repère* (glucose, fructose, lactose, amidon, cholestérol...) : seule la quantité du jour est affichée.

  Cette règle vaut partout : cercles de l'accueil, cases et moyennes de l'onglet Semaine, détail d'un nutriment,
  barres de la comparaison.
- **Cercles de complétion** : juste sous le titre, un cercle par nutriment suivi. **Dans le cercle**, son nom
  court (« Fe », « Mg », « B12 », « Prot » : clé `short` de chaque nutriment dans `config.toml`) et, en petit, la
  quantité du jour et le repère (« 366/300 mg », « 1.7/5 g max », ou « sans repère ») ; **dessous**, la part du
  repère (« 91% », en vert une fois atteint, en rouge si un maximum est dépassé), ou la quantité du jour pour un
  nutriment sans repère. Le nom complet s'affiche au survol et dans le détail. Tailles des textes : `name_size`,
  `detail_size` et `percent_size` de la section `[rings]` de `config/tailles.toml` ; espaces entre les cercles :
  `gap_horizontal` et `gap_vertical` (et `percent_gap`, entre un cercle et son pourcentage). Jusqu'à 6 nutriments suivis, ils forment une grille centrée aux lignes équilibrées (4 -> 2 + 2,
  5 -> 3 + 2, au plus `per_row` par ligne), dont les cercles rapetissent si la ligne ne tient pas dans l'écran ; au-delà,
  ils restent sur 2 lignes (`rows_max`) et on fait glisser la bande vers la gauche pour voir les autres — les
  premiers de la liste sont toujours visibles, et le repas du jour reste à l'écran. Leur taille dépend du nombre de
  nutriments suivis : un seul -> un très grand cercle (`size_max`), beaucoup -> des cercles plus petits (jusqu'au
  minimum `size`).
- **Détail d'un nutriment** : toucher un cercle (ou une case de l'onglet Semaine) l'ouvre en grand, par-dessus la page floutée. Sa barre de
  progression y est découpée en segments de couleur, un par aliment du jour, proportionnels à ce que chacun
  apporte ; la liste en dessous donne pour chaque couleur l'aliment, la quantité apportée et la part de l'apport
  recommandé. Au-delà de 7 aliments, les plus petits apports sont regroupés en « Autres aliments » (gris).
  Toucher en dehors de la carte, ou la croix, la ferme.
- **Saisir un repas** : touche le champ « Aliment » : la recherche s'ouvre **en haut de l'écran**, par-dessus la
  page floutée, pour que ses suggestions restent visibles au-dessus du clavier du téléphone. Tant que rien n'est
  tapé, elle propose les aliments que tu notes le plus souvent ; pendant la frappe, les suggestions mettent tes
  aliments personnalisés en tête, puis le ou les « aliment moyen » correspondants s'il y en a (ex. « Pain (aliment
  moyen) » en tapant « pain »), puis les noms les plus courts. Touche une suggestion (ou Entrée : l'aliment tapé
  s'il existe, sinon la 1re suggestion) ; si rien ne correspond, la recherche propose d'ajouter un nouvel aliment.
  Toucher en dehors la ferme. Une fois l'aliment choisi, la barre « Quantité » apparaît **juste dessous, dans la
  recherche** (toujours au-dessus du clavier), avec le curseur dedans : tape la quantité et appuie sur **Entrée**
  — l'aliment est ajouté au repas du jour (il n'y a pas de bouton de validation) et la recherche se ferme. Retaper
  un nom ramène les suggestions ; rouvrir la recherche après l'avoir fermée reprend à la quantité. La même
  recherche (sans la quantité) sert dans l'écran Comparer, pour corriger une entrée et pour les ingrédients d'une
  recette.
  La barre « Quantité » affiche à droite l'unité utilisée ; la petite flèche déroule la liste des unités, chacune
  avec son équivalent (« fruit (≈ 75 g) »). L'unité présélectionnée est celle que tu as utilisée la dernière fois pour cet
  aliment (grammes compris) ; pour un aliment jamais saisi, c'est son unité par défaut (pas les grammes). « Grammes » est toujours proposé ; à côté,
  **chaque aliment Ciqual a une unité par défaut** (« fruit » pour un kiwi, « tranche » pour du jambon, « verre »
  pour du lait, « cuillère à soupe » pour de l'huile, « assiette » pour des pâtes cuites...), avec son équivalent
  estimé en grammes (voir « Unités par défaut » plus bas). Une fois l'unité choisie, une ligne sous le champ
  rappelle l'équivalence utilisée (« 1 tranche ≈ 45 g », puis « 2 × 45 g = 90 g »). La dernière option du menu,
  « + Nouvelle unité », ouvre une fenêtre pour en définir une soi-même pour cet aliment (un nom et son équivalent
  en grammes, mémorisés et proposés à chaque fois que tu le retaperas) — en reprenant le nom de l'unité par défaut,
  on corrige son poids pour soi (ex. « fruit » = 100 g si tes kiwis sont gros).
- **Nutriment principal** : sous chaque entrée s'affiche le nutriment (parmi ceux choisis dans le profil) dont elle
  couvre la plus grande part de l'apport journalier recommandé, avec la quantité ingérée.
- **Ajouter** (aliment absent de la liste) : le bouton « Ajouter », sous le champ « Aliment », ouvre l'écran « Ajouter un
  aliment », qui explique en quelques mots à quoi il sert. On y crée un aliment personnalisé, soit en saisissant ses
  teneurs pour 100 g (case vide = 0), soit comme une recette (liste d'aliments avec leurs grammages, poids final
  facultatif). Il apparaît en orange (« · perso ») et en tête des suggestions ; le nom doit être unique.
  Une recette est recalculée quand on modifie un de ses ingrédients perso.
  Deux champs facultatifs permettent d'y définir tout de suite une première unité familière (ex. « part » = 250 g) ;
  d'autres pourront être ajoutées plus tard depuis l'écran principal. Les ingrédients d'une recette, eux, se
  saisissent toujours en grammes (pas d'unité à ce niveau).
- **Modifier** : touche une entrée (ou le crayon) pour changer l'aliment et/ou le grammage — toujours en grammes à
  la modification, pour ne pas avoir à deviner dans quelle unité la quantité d'origine avait été saisie ; la
  poubelle supprime l'entrée.

## Configuration : dossier `config/`

### Changer une couleur

Toutes les couleurs de l'interface sont dans **`config/couleurs.toml`**, rangées et commentées : `[theme]`
(`seed` : couleur de départ du thème, dont Flet tire boutons, onglet actif, champs... ; `""` = thème par défaut),
`[status]` (apport en cours, atteint, bas, à limiter, sans repère), `[foods]` (aliments perso, filtre végétarien),
`[charts]` (une couleur par aliment dans le détail d'un cercle et l'écran Comparer), `[text]` (textes
secondaires, erreurs...) et `[surfaces]` (cartes, rails des cercles, voile derrière une fenêtre). Une couleur
s'écrit `"#RRGGBB"`, `"#AARRGGBB"` (AA = transparence) ou par le nom d'une couleur du thème (`"primary"`).
Aucune couleur n'est écrite en dur dans les écrans (seule exception : l'encre noire ou blanche des pastilles
A, B, C de l'écran Comparer, choisie automatiquement pour rester lisible sur leur couleur).

### Changer une taille (texte, cercle, liste, marge)

Toutes les tailles de l'interface sont dans **`config/tailles.toml`**, rangées par élément et commentées :
`[text]` (tailles de texte communes à tous les écrans : `small` pour les lignes d'aide, `heading` pour les titres
de section...), `[icons]`, `[rings]` (cercles de l'accueil), `[nutrient_detail]`, `[foods_list]` (onglet
Aliments), `[lists]`, `[week]`, `[compare]`, `[food_detail]`, `[screen]` (marges, fenêtres). Change la valeur,
enregistre, relance l'app. Une valeur invalide ou une clé mal orthographiée est signalée au démarrage.
Aucune taille n'est écrite en dur dans les écrans : ils les lisent toutes dans ce fichier (via `ui/style.py`).
Règle : une **taille** -> `tailles.toml` ; une **couleur** -> `couleurs.toml` ; une durée, un seuil, un
comportement -> `config.toml`.
Pour ajouter une taille : une ligne dans `tailles.toml`, la même dans `SIZE_DEFAULTS` (`config.py`), puis
`SIZES["section"]["clé"]` dans l'écran (un test vérifie que les deux listes restent identiques).

Tout ce qui se règle sans toucher au code est dans `config/` : `config.toml` (tableau ci-dessous),
**`tailles.toml`** (toutes les tailles de l'interface, voir « Changer une taille » ci-dessous),
**`couleurs.toml`** (toutes les couleurs, voir « Changer une couleur » ci-dessous),
`unites_par_defaut.csv` (l'unité par défaut de chaque aliment, voir « Unités par défaut ») et `ressources.toml`
(liens et FAQ de l'onglet « Ressources », voir « Modifier les ressources et la FAQ »), `recettes.toml` (le catalogue
de l'onglet « Recettes », voir « Modifier le catalogue de recettes ») et `aliments_courants.csv` (les aliments
du quotidien, qui représentent leur famille dans l'onglet « Aliments » : une ligne `alim_code,aliment` par
aliment ; le code fait foi, le nom n'est là que pour s'y retrouver ; un code absent de `foods.csv` est signalé au
démarrage et ignoré).

| Section | Contenu |
| --- | --- |
| `[app]` | titre, phrase d'accroche et durée de la page de démarrage, fichier d'aliments (`foods.csv`), nombre de suggestions affichées, années d'historique du calendrier (`history_years`), nombre minimal de semaines consultables (`weeks_min`), lignes affichées avant « Voir plus » dans les onglets Aliments et Recettes (`list_page_size`), nombre d'aliments comparés et de raccourcis de l'écran Comparer (`compare_max_foods`, `compare_suggestions`) |
| `[profile]` | âge par défaut, âges min/max acceptés, tranche d'âge où « règles » est coché par défaut, groupes de nutriments suivis par un nouveau profil (`default_groups`) |
| `[display]` | seuil « apport bas » de l'onglet Semaine (`low_threshold`, en %), glissement du calendrier de la semaine (`swipe_switch_fraction`, `swipe_switch_speed`, `swipe_snap_ms`, `week_arrow_ms`), échelle maximale des barres de l'écran Comparer (`compare_scale_max`) |
| `[foods_tab]` | aliments listés par l'onglet Aliments : un par famille, courants, moyens ou tous (`mode`), préfixes qui regroupent une famille (`family_prefixes`) |
| `[vegetarian]` | filtre « Végétarien » : mots qui font qu'un aliment n'est pas végétarien (`non_vegetarian_words`) et exceptions (`exceptions`) ; voir `diet.py` |
| `[foods_build]` | réglages de `build_foods.py` : groupe requis, traitement de `< x` et de `traces` |
| `[groups."<nom>"]` | facultatif, un bloc par groupe de nutriments : la phrase (`description`) et l'icône (`icon`) affichées dans le profil |
| `[nutrients.<clé>]` | un bloc par nutriment : nom, nom court des cercles (`short`), unité, groupe, colonne du CSV, colonnes Ciqual, **repère** (`reference`, facultatif) et son sens (`goal`) |

Les références sont des tranches d'âge `[[âge_max_inclus, valeur], ...]` :

```toml
[nutrients.fer.reference]
homme = [[3, 7], [10, 11], [17, 13], [200, 11]]
femme = [[3, 7], [10, 11], [17, 13], [200, 11]]     # non réglée (et valeur de repli)
femme_regles = [[3, 7], [10, 11], [200, 16]]        # réglée (facultatif)
femme_regles_abondantes = [[3, 7], [10, 11], [200, 20]]  # abondamment réglée (facultatif)
grossesse = 16                                      # valeur unique (facultatif)
allaitement = 10                                    # valeur unique (facultatif)
```

Pour une femme, l'app prend la première clé définie pour le nutriment :

| Situation | Clés essayées dans l'ordre |
| --- | --- |
| Non réglée | `femme` |
| Réglée | `femme_regles`, `femme` |
| Abondamment réglée | `femme_regles_abondantes`, `femme_regles`, `femme` |
| Enceinte | `grossesse`, `femme` |
| Allaitement | `allaitement`, `femme` |

Un homme utilise toujours `homme`. Un nutriment qui n'a pas de valeur spécifique à une situation retombe donc sur
`femme` : il n'y a rien à renseigner pour ceux qui ne changent pas.

Le fichier est vérifié au démarrage : une faute (clé inconnue, âges dans le désordre, tranche qui s'arrête avant
`age_max`, colonne CSV en double...) donne un message qui cite le nutriment concerné, et l'app refuse de démarrer
plutôt que d'afficher de faux chiffres. Pour tester un autre fichier : `NUTRI_CONFIG=/chemin/autre.toml python main.py`.

## Organisation du code

```
nutrition_app/
├── main.py            point d'entrée (très court : délègue tout à ui/app.py)
├── config.py           lecture et validation stricte des fichiers de config/
├── nutrition.py         logique métier : profil, aliments, unités, calculs (testée, sans Flet)
├── custom_foods.py      aliments perso déjà créés : modifier, renommer partout, supprimer (testé)
├── journal.py           journal des repas : lire, ajouter, modifier, supprimer, pour n'importe quel jour (testé)
├── comparison.py        comparaison d'aliments pour l'écran « Comparer » (testée, sans Flet)
├── catalog.py           catalogue de recettes : calcule chaque recette de config/recettes.toml (testé)
├── ranking.py           classe aliments et recettes par nutriment(s) (testé, sans Flet)
├── foods_tab.py         aliments listés par l'onglet Aliments : un par famille... (testé, sans Flet)
├── diet.py              filtre « Végétarien » : aliments et recettes sans viande ni poisson (testé, sans Flet)
├── history.py           calculs sur plusieurs jours pour l'onglet « Semaine » (testés, sans Flet)
├── storage.py            sauvegarde locale (JSON) du profil, du journal, des aliments perso
├── build_foods.py         convertit la table Ciqual .xlsx en foods.csv (à lancer à la main)
├── foods.csv               base Ciqual convertie (générée par build_foods.py)
├── pyproject.toml          dépendances, nom de l'app pour « flet build », réglages de pytest
├── .gitignore              fichiers à ne pas versionner (caches, données perso data/, builds, .xlsx...)
├── config/                 fichiers de réglages, à éditer à la main
│   ├── config.toml           apports de référence, nutriments, couleurs, comportement...
│   ├── tailles.toml          toutes les tailles de l'interface (textes, cercles, listes, marges)
│   ├── couleurs.toml         toutes les couleurs de l'interface (thème, états, textes, fonds)
│   ├── unites_par_defaut.csv  unité familière par défaut de chaque aliment (+ son poids en grammes)
│   ├── ressources.toml       liens utiles et FAQ de l'onglet « Ressources »
│   ├── recettes.toml         catalogue de recettes de l'onglet « Recettes »
│   └── aliments_courants.csv aliments du quotidien : représentants préférés dans l'onglet « Aliments »
├── tests/                  tests automatiques (lancer « pytest » depuis la racine)
│   ├── test_nutrition.py     tests de nutrition.py et build_foods.py
│   ├── test_config.py        tests de config.py
│   ├── test_ui_imports.py    chaque écran se charge (tailles lues dans tailles.toml comprises)
│   ├── test_journal.py       tests de journal.py
│   ├── test_custom_foods.py  tests de custom_foods.py
│   ├── test_history.py       tests de history.py
│   ├── test_comparison.py    tests de comparison.py
│   ├── test_catalog.py       tests de catalog.py et de config/recettes.toml
│   ├── test_ranking.py       tests de ranking.py
│   ├── test_foods_tab.py     tests de foods_tab.py
│   ├── test_diet.py          tests de diet.py (filtre végétarien)
│   ├── test_dates.py         tests de ui/dates.py
│   ├── test_navigation.py    cohérence des onglets de la barre du bas
│   └── foods_demo.csv        mini-base utilisée par les tests
└── ui/                          interface graphique (Flet) : un fichier par écran
    ├── app.py                     assemble l'app (charge les données, relie les écrans)
    ├── context.py                   état partagé (AppContext) et routeur entre écrans
    ├── style.py                      réglages de l'interface lus dans config/ (couleurs, tailles, durées, limites)
    ├── dates.py                      dates en français (« Hier », « Mardi 23 septembre », semaines...)
    ├── layout.py                     show_screen() : affiche un écran (barres du haut et du bas, marges) ;
    │                                  show_popup() : une carte par-dessus la page floutée (au centre, ou en haut)
    ├── food_search.py                recherche d'un aliment, en haut de l'écran (suggestions au-dessus du clavier)
    ├── navigation.py                 barre du bas : la liste des onglets (TABS)
    ├── widgets.py                     petits widgets réutilisés (suggestion d'aliment, saisie d'une quantité en
    │                                  grammes ou en unité familière, formatage)
    ├── splash.py                      écran de démarrage
    ├── welcome.py                      écran de bienvenue (premier lancement)
    ├── profile_view.py                  fiche du profil (lecture seule)
    ├── profile_edit.py                   formulaire du profil
    ├── custom_food.py                     écran « Ajouter / Modifier un aliment ou une recette »
    ├── recipes.py                          onglet Recettes (classement par un ou plusieurs nutriments)
    ├── foods.py                            onglet Aliments (classement par un nutriment)
    ├── browse.py                           briques communes à ces deux onglets (classement, lignes, comparer)
    ├── compare.py                          écran Comparer (barres par nutriment)
    ├── food_detail.py                      fiche d'un aliment ou d'une recette (teneurs ; comparer, modifier, supprimer)
    ├── home.py                             onglet Accueil (saisie, cercles, repas) pour n'importe quel jour
    ├── rings.py                            cercles de l'accueil (grille, grand cercle à segments)
    ├── nutrient_detail.py                  détail d'un nutriment pour un jour (cercle agrandi, part de chaque aliment)
    ├── week.py                             onglet Semaine (taux jour par jour)
    └── resources.py                        onglet Ressources (liens, FAQ)
```

Deux couches bien séparées : `nutrition.py`, `journal.py`, `custom_foods.py`, `comparison.py` et `history.py` (+ `config.py`, `storage.py`, `build_foods.py`)
portent toute la logique et ne dépendent pas de Flet — c'est ce que testent les fichiers de `tests/`. `ui/` ne fait
que l'afficher : chaque écran est une fonction `show_xxx(ctx)` dans son propre fichier, qui construit son contenu
puis l'affiche avec `show_screen(ctx, contenu, ...)` (`ui/layout.py`). Aucun écran ne connaît un
autre écran directement — pour changer d'écran, on appelle `ctx.router.show_yyy()` plutôt que d'importer la
fonction. C'est `ui/app.py` qui construit l'état partagé (`AppContext`, dans `ui/context.py`) et relie les
écrans entre eux au démarrage ; c'est le seul fichier qui les connaît tous.

**Ajouter un écran** : crée `ui/mon_ecran.py` avec une fonction `show_mon_ecran(ctx)` qui termine par
`show_screen(ctx, contenu)`, ajoute `show_mon_ecran` à la classe `Router` dans `ui/context.py`, puis branche-le
dans `ui/app.py` (`ctx.router.show_mon_ecran = lambda: show_mon_ecran(ctx)`). Les autres écrans n'ont rien à
savoir de plus pour pouvoir y naviguer (`ctx.router.show_mon_ecran()`).

**Ajouter un onglet à la barre du bas** : même chose, avec `show_screen(ctx, contenu, tab="mon_onglet")`, plus
une ligne dans `TABS` (`ui/navigation.py`) : clé, libellé, icônes, et nom de l'écran dans le Router. L'ordre de
`TABS` est l'ordre des onglets ; `tests/test_navigation.py` vérifie que chaque onglet mène bien à un écran.

**Où mettre un réglage** : tout ce qu'on peut vouloir ajuster sans toucher au code (couleurs, tailles, durées,
seuils, limites) va dans `config/config.toml`, avec sa valeur par défaut et sa vérification dans `config.py` ; les
écrans le lisent via `ui/style.py`. Seules les cotes de mise en page propres à un écran (hauteur d'une ligne,
marge...) restent des constantes en haut de son fichier.

**Ajouter un nutriment** : voir plus bas — ça se passe entièrement dans `config.toml`, aucun fichier de `ui/`
à toucher.

| Fichier | Rôle |
| --- | --- |
| `config/config.toml` | **Configuration** : références, nutriments, couleurs, options (à éditer à la main) |
| `config/tailles.toml` | **Toutes les tailles** de l'interface : textes, cercles, listes, marges (à éditer à la main) |
| `config/couleurs.toml` | **Toutes les couleurs** de l'interface : thème, états des apports, textes, fonds (à éditer à la main) |
| `config/unites_par_defaut.csv` | **Unité par défaut** de chaque aliment et son poids en grammes (à éditer à la main ou dans un tableur) |
| `config.py` | Lecture et validation des fichiers de `config/` |
| `main.py` | Point d'entrée Flet (délègue à `ui/app.py`) |
| `ui/` | Interface : un fichier par écran, voir l'arborescence ci-dessus |
| `nutrition.py` | Logique : chargement du CSV, apports de référence, calculs |
| `custom_foods.py` | Aliments perso déjà créés : où ils servent, modification et renommage répercutés partout, suppression |
| `journal.py` | Journal des repas : entrées d'un jour, ajout, modification, suppression (n'importe quel jour) |
| `comparison.py` | Comparaison d'aliments : sélection, portion, part de l'apport recommandé, échelle des barres |
| `catalog.py` | Catalogue de recettes : calcule les recettes de `config/recettes.toml` (teneurs, portion) |
| `ranking.py` | Classement des aliments et des recettes par un ou plusieurs nutriments |
| `foods_tab.py` | Aliments listés par l'onglet Aliments : un par famille de variantes, courants, moyens ou tous |
| `diet.py` | Filtre « Végétarien » : d'après le nom (règles `[vegetarian]` de `config.toml`) et, pour une recette, ses ingrédients |
| `history.py` | Logique sur plusieurs jours : semaines, taux par jour, moyennes (onglet « Semaine ») |
| `config/recettes.toml` | **Catalogue de recettes** de l'onglet Recettes (à éditer à la main) |
| `config/aliments_courants.csv` | **Aliments courants** : représentants préférés de leur famille dans l'onglet Aliments (à éditer à la main ou dans un tableur) |
| `config/ressources.toml` | **Contenu de l'onglet Ressources** : liens utiles et FAQ (à éditer à la main) |
| `foods.csv` | Base Ciqual convertie (valeurs pour 100 g), générée par `build_foods.py` |
| `build_foods.py` | Convertit la table Ciqual `.xlsx` en `foods.csv` (à lancer sur ton ordinateur) |
| `tests/foods_demo.csv` | Mini-base de 45 aliments utilisée par les tests |
| `storage.py` | Sauvegarde du profil, du journal, des aliments personnalisés et des unités familières (JSON local) |
| `tests/test_nutrition.py` | Tests unitaires de la logique |
| `tests/test_config.py` | Tests de la validation des fichiers de `config/` |
| `tests/test_ui_imports.py` | Chaque écran se charge : toutes les tailles qu'il lit existent dans `tailles.toml` |
| `tests/test_journal.py` | Tests de la modification du journal |
| `tests/test_custom_foods.py` | Tests de la modification / suppression des aliments perso |
| `tests/test_history.py` | Tests des calculs de l'onglet « Semaine » |
| `tests/test_comparison.py` | Tests des calculs de l'écran « Comparer » |
| `tests/test_catalog.py` | Tests du catalogue de recettes (`catalog.py`, `config/recettes.toml`) |
| `tests/test_ranking.py` | Tests du classement par nutriment(s) (`ranking.py`) |
| `tests/test_foods_tab.py` | Tests des aliments listés par l'onglet Aliments (`foods_tab.py`) |
| `tests/test_diet.py` | Tests du filtre végétarien (`diet.py`) |
| `tests/test_dates.py` | Tests des dates écrites en français (`ui/dates.py`) |
| `tests/test_navigation.py` | Vérifie que chaque onglet de la barre du bas mène à un écran existant |
| `.gitignore` | Ce que git doit ignorer : caches Python/pytest, `data/` (tes données perso quand tu lances l'app en local), sorties de `flet build`, table Ciqual `.xlsx`, archives `.zip` |

## Nom et identité de l'app

Le nom **affiché** se change librement : `product` dans `pyproject.toml` (sous l'icône du téléphone) et
`title` dans `config/config.toml` (démarrage, bienvenue). L'**identité** de l'app, elle, ne doit jamais changer :
`bundle_id = "com.example.nutri_suivi"` dans `pyproject.toml` (et le nom du projet, `[project] name`). C'est à
elle que le téléphone rattache les données (profil, journal, aliments et recettes perso, unités). Tant qu'elle
et la clé de signature restent les mêmes, une nouvelle version s'installe **par-dessus** l'ancienne et garde
tout ; avec un autre `bundle_id`, le téléphone verrait une autre app, qui repartirait de zéro.

`pyproject.toml` impose aussi la version d'une dépendance Flutter (`jni`, section
`[tool.flet.flutter.pubspec.dependency_overrides]`) : sans elle, `flet build apk` échoue.

Pour publier une mise à jour : `flet build apk` depuis le même ordinateur (même clé de signature, ou le même
keystore si tu en as configuré un), puis installer l'APK sur l'ancienne app, **sans la désinstaller** (désinstaller
efface ses données).

## Mettre à jour la base Ciqual

```bash
pip install openpyxl
python build_foods.py "Table Ciqual 2025_FR_2025_11_03.xlsx"
```

La colonne Ciqual qui alimente chaque nutriment se règle dans `config/config.toml` (`ciqual = [...]`, expressions
régulières sur l'en-tête, essayées dans l'ordre ; une sous-liste = valeurs additionnées). Repli actuel :
vitamine B9 = équivalents folates (DFE) sinon folates totaux ; vitamine E = alpha-tocophérol sinon « vitamine E » ;
vitamine D = D sinon D2 + D3.
Nettoyage : `-` = manquant (compté 0), virgules décimales converties ; `traces` et `< x` = 0 par défaut
(choix prudent, modifiable dans `[foods_build]`). Les aliments sans aucun minéral renseigné sont écartés.
À la fin, le script liste les aliments qui n'ont pas encore d'unité par défaut dans `config/unites_par_defaut.csv`
(les nouveautés d'une mise à jour Ciqual) : ajoute-leur une ligne (ils restent utilisables en grammes en attendant).

## Ajouter un nutriment

1. Ajoute un bloc `[nutrients.<clé>]` dans `config/config.toml` (nom, unité, groupe, `csv_column`, `ciqual`).
2. Choisis son repère :
   - *à atteindre* : un bloc `[nutrients.<clé>.reference]` (tranches d'âge `homme` et `femme`, voir plus haut) ;
   - *à limiter* : le même bloc, plus `goal = "max"` dans le bloc du nutriment ;
   - *sans repère* : pas de bloc `reference` — l'app affichera seulement la quantité.
3. Relance `build_foods.py` pour créer la colonne dans `foods.csv`.

Aucun changement de code : la pastille du profil, le cercle de l'accueil, la ligne de la semaine et la carte de
la comparaison se génèrent automatiquement. Un nouveau `group` crée une nouvelle carte dans le profil ; pour
lui donner une phrase et une icône, ajoute un bloc `[groups."<nom>"]`.

Les repères des macronutriments (protéines, glucides, lipides) sont des moyennes : les besoins réels dépendent du
poids et de la dépense d'énergie, que le profil ne connaît pas (voir les commentaires de `config.toml`).

## Unités par défaut

`config/unites_par_defaut.csv` donne, pour **chacun des 2 874 aliments de `foods.csv`**, une unité familière et son
poids en grammes. Il s'ouvre dans n'importe quel tableur (encodage UTF-8, séparateur virgule) :

```csv
alim_code,aliment,unite,grammes
13021,"Kiwi, chair sans peau, avec pépins, cru",fruit,75
28900,"Jambon cuit, supérieur",tranche,45
9811,"Pâtes sèches, standard, cuites, sans sel ajouté",assiette,250
```

- `alim_code` relie la ligne à l'aliment (c'est le code Ciqual, repris dans `foods.csv`) ; `aliment` n'est là que
  pour s'y retrouver.
- Les grammes sont ceux de la **partie comestible, dans l'état décrit par le nom** (cru, cuit, égoutté...), comme les
  teneurs Ciqual : « fruit » = 75 g pour un kiwi épluché, « portion crue » = 80 g pour des pâtes sèches, « boîte » =
  105 g de thon égoutté.
- Pour qu'un aliment n'ait **pas** d'unité (seulement les grammes), laisse `unite` et `grammes` vides.
- Le fichier est vérifié au démarrage (code en double, grammes non numériques ou nuls, unité nommée « grammes »...),
  avec le numéro de la ligne fautive ; un test vérifie aussi que chaque aliment de `foods.csv` y figure.

**D'où viennent ces valeurs ?** Aucune table publique ne donne une unité ménagère pour chaque aliment Ciqual ; ce
sont donc des **estimations** : une unité par sous-groupe Ciqual (ex. « verre » 200 g pour les jus, « pot » 125 g
pour les yaourts, « portion » 30 g pour les fromages), affinée aliment par aliment là où c'était nécessaire
(kiwi 75 g, pomme 150 g, tranche de jambon cru 15 g, œuf 50 g, carré de chocolat 5 g, steak haché 100 g cru /
75 g cuit...), à partir des tailles de portions et des conditionnements courants en France, puis relues une à une.
Ce sont de bons ordres de grandeur, pas des pesées : la ligne d'aide sous le champ affiche toujours l'équivalence
utilisée, « + Nouvelle unité » permet de la corriger pour soi dans l'app, et une valeur fausse se corrige
définitivement dans ce fichier (aucun code à toucher).

## Modifier le catalogue de recettes

Les recettes de l'onglet « Recettes » sont dans `config/recettes.toml`, à compléter sans toucher au code :

```toml
[[recipes]]
name = "Soupe de lentilles"
category = "Soupe"
servings = 4                 # nombre de parts : 1 part = poids du plat / servings
final_weight = 1200          # facultatif : poids du plat fini, s'il perd ou gagne de l'eau à la cuisson
ingredients = [
  ["Lentille verte, bouillie/cuite à l'eau", 400],   # nom EXACT d'un aliment de foods.csv, grammes
  ["Carotte, bouillie/cuite à l'eau, fondante", 200],
]
```

Chaque recette est calculée au démarrage à partir de ses ingrédients (`catalog.py`) et devient un aliment comme
les autres : on peut la noter dans un repas (« 1 part »), la classer, la comparer. Un ingrédient introuvable ou
un nom déjà pris donne un message qui cite la recette ; `tests/test_catalog.py` vérifie que le fichier livré
correspond bien à `foods.csv`.

## Modifier les ressources et la FAQ

L'onglet « Ressources » affiche, dans l'ordre, les blocs de `config/ressources.toml` :

```toml
[[links]]
group = "Carence en fer"            # rubrique : les liens d'une même rubrique sont regroupés
title = "Anémie par carence en fer (ameli.fr)"
url = "https://www.ameli.fr/assure/sante/themes/anemie-par-carence-en-fer"
description = "Une phrase d'explication (facultatif)."

[[faq]]
question = "Où sont enregistrées mes données ?"
answer = "Uniquement sur ton appareil."
```

Pour ajouter une question ou un lien, copie un bloc et modifie-le ; aucun code à toucher. Le fichier est vérifié
au démarrage (clé manquante ou inconnue, lien qui ne commence pas par `http://` ou `https://`...), avec un message
qui indique le bloc fautif.

## Avertissement

Les aliments viennent de la vraie table Ciqual, mais les apports de référence de `config/config.toml`
sont des ordres de grandeur saisis pour le prototype (inspirés EFSA/ANSES), et les unités par défaut sont des
estimations : à vérifier avant tout usage réel.
Cette app n'est pas un dispositif médical.
