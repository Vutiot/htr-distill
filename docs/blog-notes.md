# Faits notables pour le billet

Recueil à compléter à chaque étape du projet. Un fait par entrée : le constat, les chiffres, la source,
la réserve à garder. Les chiffres viennent des fichiers de `results/`.

Les passages notés « Opus 5.5 par Claude Code » du 21 décembre 2026 ont très probablement été lus par
Opus 5.6 (voir le fait 6). Leurs fichiers gardent l'étiquette `claude-opus-5-5`.

## 1. Un adaptateur LoRA excellent sur RIMES ne transfère pas

- **Constat** : Qwen3-VL-8B affiné par LoRA sur RIMES lit très bien RIMES, mais ne lit pas mieux POPP et lit plus
  mal Belfort.
- **Chiffres** : RIMES test, CER brut 2,05 % [1,31 ; 2,91], contre 3,37 % pour PyLaia + modèle de langue. Hors
  domaine, CER brut avant → après LoRA : POPP 55,62 → 56,36 % (+0,74 point [-12,04 ; +12,92], non significatif),
  Belfort 33,78 → 46,83 % (+13,05 points [+3,85 ; +23,07]).
- **Source** : `results/pod-rtx4090-runs.md`.
- **Réserve** : une partie de la dégradation vient de boucles de répétition (16 lignes sur POPP, 18 sur Belfort).

## 2. Les erreurs du teacher sur RIMES sont surtout celles de la référence

- **Constat** : 9 lignes du test RIMES portent le texte d'une ligne voisine ; tous les modèles lisent ce que
  montre l'image.
- **Chiffres** : ces 9 lignes font 60 % des erreurs de caractères du teacher (415 sur 694). Sans elles, son
  CER brut passe de 1,75 % à 0,58 %.
- **Source** : `results/teacher-calibration.md`, section « RIMES: 9 test lines have the wrong ground truth ».
- **Réserve** : trouvées en regardant les pires lignes du teacher ; il peut y en avoir d'autres. RIMES est public
  depuis longtemps : une contamination du teacher n'est pas exclue.

## 3. Près de la moitié du CER brut sur POPP vient des conventions

- **Constat** : points d'abréviation, casse et ponctuation pèsent autant que les vraies erreurs de lecture.
- **Chiffres** : teacher sur POPP test, CER brut 12,11 %, 6,43 % sans casse ni ponctuation (47 % de moins). Sur
  les 150 lignes de validation : 11,08 % → 5,61 %.
- **Source** : `results/teacher-calibration.md`, tables par niveau de normalisation.
- **Réserve** : une part de l'écart est légitime (une abréviation mal ponctuée reste un écart à la source).

## 4. L'effort de réflexion n'aide presque pas à lire une ligne isolée

- **Constat** : de « low » à « high », le teacher ne réfléchit pas ; seul « max » réfléchit vraiment, et il n'aide
  que sur les chiffres.
- **Chiffres** : 116 jetons de sortie par ligne de low à high (la transcription seule). Max contre défaut : CER
  des chiffres -4,3 points [-8,3 ; -0,3], CER brut -0,1 [-1,0 ; +0,7], pour 14,4 s par ligne au lieu de 0,8 et
  2,4 fois le prix.
- **Source** : `results/teacher-calibration.md`, table des efforts.
- **Réserve** : passages du 21 décembre, étiquetés Opus 5.5, très probablement lus par Opus 5.6.

## 5. Le classement des modèles dépend de la tâche

- **Constat** : Fable arrive devant Opus dans des comparatifs publiés, mais derrière sur POPP, à tous les niveaux
  d'effort.
- **Chiffres** : Fable 5.2 moins bon de 1,6 à 2,4 points de CER brut ; aussi plus d'erreurs silencieuses (8 à 9 %
  des mots, contre 5,3 % pour Opus au défaut).
- **Source** : `results/teacher-calibration.md` (section Fable), `results/teacher-doubt.md` ;
  [article de Verso](https://verso-genealogy.github.io/articles/en/models/),
  [article d'AIMultiple](https://aimultiple.com/handwriting-recognition).
- **Réserve** : la comparaison avec AIMultiple a été faite en conversation et n'est pas consignée dans
  `results/`. Verso classe sur des noms de registres russes envoyés un par un, pas sur des lignes de tableau.
  Les passages « Opus » cités sont du 21 décembre (très probablement Opus 5.6).

## 6. La comparaison des passages a repéré un changement de modèle

- **Constat** : le 22 décembre, « Opus 5.5 par Claude Code » s'est mis à lire 3,5 points plus mal. En comparant
  les passages entre eux, on a vu que ceux du 21 lisaient comme Opus 5.6, et ceux du 22 comme Opus 5.5 par l'API.
- **Chiffres** : CER sans ponctuation, 150 lignes POPP : 5,61 (21/12) contre 9,1 (22/12) et 9,52 (Opus 5.5 par
  OpenRouter, 21/12). Opus 5.6 : 5,59 à 5,89. Distance entre les lectures du 21 et celles d'Opus 5.6 : 1,2 à 1,6 %,
  comme entre deux passages d'un même modèle.
- **Source** : `results/teacher-variance.md`.
- **Réserve** : explication probable, pas prouvée : l'auteur participait au bêta-test d'Opus 5.6. Conséquence :
  le gain de 3,8 points attribué au harness Claude Code face à l'API était sans doute une différence de modèle.

## 7. Un second lecteur différent voit deux fois plus d'erreurs qu'un second passage

- **Constat** : relire les mots où Opus 5.6 et Carbon low divergent trouve près de la moitié des erreurs d'Opus ;
  un second passage d'Opus n'en trouve qu'un quart, car un modèle refait ses propres erreurs.
- **Chiffres** : Opus contre Carbon, environ 120 mots en désaccord sur environ 1 230 (10 %), qui contiennent 43 à
  46 % des erreurs d'Opus. Opus contre Opus : 56 à 58 mots, 20 à 25 % des erreurs. Les mots où Opus et Carbon
  s'accordent restent faux dans environ 9 % des cas (97 mots).
- **Source** : `results/teacher-variance.md` ; calcul avec `scripts/teacher_variance.py`.
- **Réserve** : « faux » veut dire différent de l'annotation humaine de POPP, qui se trompe parfois (fait 9).

## 8. Trier la relecture par les doutes du modèle ne sert presque à rien

- **Constat** : les deux modèles signalent des doutes sur presque toutes les lignes ; ne relire que les
  désaccords signalés épargne peu de mots, et ces mots sont souvent faux.
- **Chiffres** : Opus 5.6 signale environ deux erreurs sur trois (rappel 65-66 %), avec une précision de 41-42 %.
  La règle épargne 6 à 12 % des mots en désaccord et laisse passer 2 à 7 erreurs de plus.
- **Source** : `results/teacher-variance.md`, `results/teacher-doubt.md`.
- **Réserve** : mesuré sur 150 lignes POPP ; à revoir sur la nouvelle collection.

## 9. Le jugement humain à l'aveugle ne départage pas Opus et Carbon

- **Constat** : jugées à l'aveugle sur l'image, les 82 lignes où les deux lectures diffèrent ne donnent pas de
  vainqueur ; l'humain rejoint l'annotation de POPP dans 7 cas sur 10.
- **Chiffres** : Opus meilleur 36 fois, Carbon 28, aucun 18 (test des signes, p = 0,38). Côté gauche choisi 33
  fois sur 64 : pas de biais de position. Accord avec l'annotation de POPP sur 40 des 56 lignes où les deux
  tranchent (71 %, IC 95 % de 59 à 82 %). L'annotation, elle, donne 47 lignes à Opus, 26 à Carbon et 9 égalités.

  | Choix de l'humain | POPP plus proche d'Opus | POPP plus proche de Carbon | Égalité |
  |---|---|---|---|
  | Opus (36) | 25 | 5 | 6 |
  | Carbon (28) | 11 | 15 | 2 |
  | Aucun (18) | 11 | 6 | 1 |

- **Les 16 désaccords**, relus sur l'image par Claude (pas par un paléographe) :
  - le choix humain se défend très bien, l'écart venant de la mesure par distance (codes notés en marge,
    chiffres justes) : lignes 29, 58, 62, 65, 134. Ligne 62 : le « 1 » isolé lu par Carbon est bien sur la page,
    et l'annotation l'omet ; le code est incertain (lu 21344 par les deux modèles, 21399 par l'annotation, qui est
    le code des concierges ailleurs dans POPP ; les deux derniers chiffres peuvent être des 9 à queue) ;
  - l'annotation de POPP semble fausse : ligne 54 (l'image montre un nom proche de « Arnoult » ou « Arnould »,
    pas « Armantz » ; impossible de départager les deux modèles) ;
  - discutables : lignes 25, 39, 125, 145 ;
  - l'annotation semble avoir raison : lignes 2, 18, 28, 49, 89, 102.
- **Source** : `results/popp_validation_judgement/`, `results/teacher-other-models.md`.
- **Réserve** : lectures du 21 décembre (Opus très probablement 5.6). **Leçon** : une ligne isolée prive aussi
  l'humain du contexte (colonnes, ligne coupée, codes de la ligne voisine) ; la page de correction devra
  montrer les lignes voisines.

## 10. Le métier permet de contrôler le code

- **Constat** : dans POPP, la plupart des métiers fréquents portent toujours le même code à 5 chiffres ; une table
  tirée de l'entraînement sert à vérifier les codes lus par un teacher, ou ceux de l'annotation.
- **Chiffres** : 51 règles (un mot vu dans au moins 5 lignes de l'entraînement ayant un code, avec le même code
  dans au moins 80 % des cas). Quand une règle s'applique, l'annotation humaine la suit dans 71 lignes sur 74 de la
  validation et 87 sur 96 du test. Sur les 92 codes des 150 lignes de validation (dernier nombre à 5 chiffres,
  séparateurs ignorés) : Opus 5.6 en lit 66 à 67 justes sur 3 passages, Carbon low 59 à 66 selon le passage ;
  pas d'écart net. Le passage de Carbon à 59 (du 21 décembre) remonte à 64 si l'on accepte n'importe quel
  séparateur à l'intérieur du code (« 18. 377 », lignes 101, 103, 116, 118, 119).
- **Exemple** : validation_00085, « Docteur », est annoté 19380, alors que les 5 lignes de docteurs et
  médecins de l'entraînement ont toutes 19382 et que les 3 passages d'Opus 5.6 lisent 19382 : l'annotation est
  probablement fausse.
- **Source** : calcul sur `data/raw/popp/*.parquet` et les passages de `results/popp_validation*` (non
  consigné dans un script du dépôt).
- **Réserve** : seuls les codes à 5 chiffres sont comptés ; une dizaine de lignes ont un code à 4 chiffres
  (comme 9132), qu'un autre calcul ajoute pour arriver à 102 codes. Quelques règles reposent sur un prénom ou un lieu et sont fortuites. Ces règles servent à évaluer
  les teachers, jamais à les guider : le teacher reste sans contexte propre au corpus.

## 11. Le modèle le plus cher n'est pas le meilleur lecteur

- **Constat** : GPT 6.3 Astra, le modèle le plus cher essayé (8 $ et 40 $ par million de tokens), lit
  POPP deux fois moins bien qu'Opus 5.6, et l'effort medium n'aide pas.
- **Chiffres** : sur 150 lignes de validation, CER nopunct 12,4 à 12,7 % contre 5,6 à 5,9 % pour Opus
  5.6 et 6,1 à 6,5 % pour Carbon low ; 31 à 34 codes à 5 chiffres justes sur 92, contre 61 pour Opus.
  Écart apparié de CER brut avec Opus : +7,2 à +7,9 points. Comme second lecteur, il conteste deux fois
  plus de mots que Carbon pour une vingtaine d'erreurs d'Opus attrapées en plus, soit environ six mots à
  relire par erreur supplémentaire.
  Les images n'étaient pas réduites (288 tokens par ligne, avec ou sans `detail: original`) ; les agrandir
  deux fois n'améliore Astra qu'un peu (CER nopunct 10,6 %, 38 codes justes).
- **Exemple** : 18377 lu 18217, 22408 lu 21408, « Chinais » lu « Chimais ».
- **Source** : `results/teacher-other-models.md`, section GPT 6.3 Astra.
- **Réserve** : un seul fonds, un seul prompt (v1, écrit et réglé avec Claude), efforts high et plus non
  essayés. Opus passe par Claude Code, image par image, et Astra par l'API, 25 images par requête : une
  petite partie de l'écart peut venir de la route. Coût total environ 3 $.

## 12. Un petit modèle hors ligne apprend un fonds inconnu sans transcription humaine

- **Constat** : entraîné seulement sur les lectures d'Opus 5.6, un modèle de 8 milliards de paramètres divise ses mots
  faux par 2,5 sur un fonds que personne n'a transcrit. Il reste loin du teacher.
- **Chiffres** (mairie de Poissy, 202 lignes vérifiées à la main, WER nopunct) : Qwen 41,3 % sans entraînement, puis 28,0,
  21,6 et 16,8 % avec 200, 1 000 et 5 000 lignes. PyLaia : 81,4, puis 67,2, 54,6 et 36,9 %. Opus : 4,8 %.
- **Exemple** : « sation de leurs signatures. » est lu juste par Qwen et « signatières » par PyLaia.
- **Source** : `results/poissy-students.md`.
- **Réserve** : un seul entraînement par taille, un seul fonds ; les mêmes mains peuvent être dans l'entraînement et le
  test ; PyLaia est testé sans modèle de langue.
