# htr-distill : brief du projet

*Rédigé le 21/12/2026. Ce document fixe le cadrage. Les durées et les coûts sont des estimations à ±50 %, pas des mesures.*

**Description GitHub :** *Distilling a frontier model's handwriting transcriptions into a small offline model: small VLM vs PyLaia on unannotated French archives.*

## La question

Une archive reçoit un fonds manuscrit que personne n'a transcrit. Elle peut payer des transcripteurs pour annoter des lignes d'entraînement, ou faire annoter par un grand modèle. **Un petit modèle entraîné sur les annotations d'un grand modèle peut-il lire ce fonds, et à partir de combien de lignes ?** Le petit modèle tourne ensuite chez l'archive, hors ligne, pour un coût faible.

On compare deux élèves :
- un **petit VLM** fine-tuné (LoRA) : il comprend le contexte de la phrase, au risque de « corriger » ce qu'il lit ;
- **PyLaia**, le modèle spécialisé ligne par ligne, caractère par caractère, utilisé en production par Teklia.

Le résultat attendu est une conclusion qu'une archive peut appliquer : quel élève choisir, avec combien de lignes annotées, pour quel taux d'erreur et quel coût.

Ce qui n'est pas encore vérifié : qu'aucune publication ne traite déjà cette question exacte. Faire une recherche bibliographique rapide au début.

## Les étapes

### 1. Reproduire (fondations)

- Jeux de lignes Teklia sur Hugging Face (parquet, colonnes `image` + `text`, lignes à 128 px de haut, licence MIT) :
  - [RIMES-2011](https://huggingface.co/datasets/Teklia/RIMES-2011-line) : lettres modernes en français, 10 188 / 1 138 / 778 lignes ;
  - [POPP](https://huggingface.co/datasets/Teklia/POPP-line) : recensements de Paris, début XXe, 3 835 / 480 / 479 lignes ;
  - [Belfort](https://huggingface.co/datasets/Teklia/Belfort-line) : délibérations municipales 1813-1921, 25 800 / 3 102 / 3 819 lignes.
- PyLaia : charger [`pylaia-rimes`](https://huggingface.co/Teklia/pylaia-rimes) et retrouver son CER/WER publié sur le test RIMES (4,53 / 15,06 sans modèle de langue). Puis le réentraîner nous-mêmes pour valider notre pipeline.
- VLM : zero-shot, puis fine-tuning sur RIMES, tests sur RIMES (en domaine), POPP et Belfort (hors domaine).

### 2. Calibrer le professeur

- Claude (via l'abonnement Claude Code, en mode non interactif `claude -p`, 20 à 50 lignes par appel) transcrit les lignes de test de RIMES et de POPP, dont on connaît la vérité.
- On mesure son CER/WER, et surtout ses types d'erreurs : mots modernisés, abréviations développées, noms propres remplacés.
- Fixer et noter le modèle exact, le prompt et la date : toutes les annotations doivent venir du même professeur.

### 3. Choisir le nouveau fonds

- Un fonds public, non annoté, sous licence ouverte : registres ou délibérations d'archives départementales, Gallica, etc. Il doit être segmenté en lignes (réutiliser l'outillage de segmentation Teklia ou kraken).
- Critère de difficulté : le professeur fait entre 5 et 15 % de CER sur un pilote de 50 lignes vérifiées à la main. En dessous, la tâche est triviale. Au-dessus, les étiquettes sont trop bruitées.
- **Jeu de test vérifié par un humain : environ 200 lignes**, corrigées à la main à partir des sorties du professeur. C'est indispensable, sinon on mesure le professeur avec lui-même.

### 4. Distiller et mesurer la courbe

- Le professeur annote 200, 1 000 puis 5 000 lignes du nouveau fonds.
- Les deux élèves (VLM et PyLaia) sont entraînés sur chaque taille.
- Pour chaque point, on mesure : CER/WER de l'élève sur les 200 lignes vérifiées, comparés à ceux du professeur.
- **Question clé : l'élève dépasse-t-il son professeur ?** Avec des étiquettes bruitées, c'est possible. Les deux issues sont un résultat.

### 5. Optionnel, si le temps le permet

- Lequel sait dire quand il se trompe ? À budget de relecture fixé (par exemple 10 % des lignes), comparer les confiances de PyLaia et du VLM. Variante peu coûteuse : envoyer en relecture les lignes où les deux élèves ne sont pas d'accord.

## Les modèles

- **VLM principal : un modèle d'environ 8B**, comme celui qu'utilise Teklia. Candidats : Qwen3-VL-8B (format de leur outil [`atr_llm_qwen`](https://doc.teklia.com/atr_llm_qwen/usage/predict/)) ou Qwen2.5-VL-7B (leur modèle [DAI-CReTDHI](https://huggingface.co/Teklia/Qwen2.5-VL-7B-DAI-CReTDHI-RecordGold-ATR)). QLoRA via Unsloth.
- **Secours :** un 2-3B (Qwen2.5-VL-3B ou Qwen3-VL-2B) si le 8B ne passe pas.
- **PyLaia :** environnement séparé (Python 3.9-3.10, ancien PyTorch).

## Les métriques

- CER et WER bruts, et normalisés (casse, ponctuation, abréviations) : les conventions de transcription changent d'un fonds à l'autre.
- Taux d'insertions et de « corrections » : sortie fautive qui est un vrai mot alors que la vérité terrain n'en est pas un. C'est le défaut propre aux VLM, que le CER ne voit pas.
- Intervalles de confiance (bootstrap par ligne) et test apparié pour les comparaisons entre modèles.
- Coût : heures de GPU, coût d'inférence par 1 000 lignes, latence par ligne.

## Le matériel et le budget

- **Développement et débogage :** la Quadro RTX 5000 louée chez OVH (16 Go, Turing, pas de bf16 : fp16 uniquement). L'éteindre quand elle ne calcule pas.
- **Gros runs :** RTX 4090 louée chez RunPod Community (~0,34 $/h).
- Estimation pour le fine-tuning du 8B sur RIMES (3 epochs + évaluations) : 8 à 13 h sur 4090 (~3 à 4,5 $), contre 31 à 46 h sur la Quadro.
- La courbe de distillation demande plusieurs petits fine-tunings : calcul du même ordre, à réestimer une fois les premiers temps mesurés.
- Annotation : comprise dans l'abonnement Claude Code. Compter plusieurs jours pour 5 000 lignes à cause des limites d'usage.

## Les risques

1. **Versions logicielles :** Unsloth, transformers et le support du fp16 sur Turing. Garde-fou : si le fine-tuning du 8B n'aboutit pas en une journée, passer au 2-3B.
2. **Lignes très larges** (Belfort jusqu'à 10 100 px) : plafonner `max_pixels` et `max_new_tokens`.
3. **Contamination :** RIMES est public depuis longtemps et a pu entrer dans le pré-entraînement des VLM. C'est une raison de plus pour le nouveau fonds.
4. **Segmentation du nouveau fonds :** si elle est mauvaise, elle pollue toute la mesure. La vérifier sur un échantillon.
5. **Quotas de l'abonnement :** prévoir la reprise des annotations interrompues (fichier JSONL écrit ligne par ligne).

## Les livrables

- Le dépôt `htr-distill` : code reproductible (chargement, entraînement, évaluation), résultats bruts, figures, README en anglais avec le tableau des résultats.
- Un billet en français pour le portfolio, dans le format des autres billets : une question, une figure principale (la courbe CER selon le nombre de lignes annotées, élèves contre professeur), et une conclusion applicable.

## Le calendrier indicatif

| Semaine | Travail |
|---|---|
| 1 | Pipeline de données, métriques, PyLaia reproduit, VLM zero-shot et premier fine-tuning sur RIMES |
| 2 | Professeur calibré, choix du nouveau fonds, segmentation, 200 lignes de test vérifiées, annotation |
| 3 | Courbe de distillation, analyse des erreurs, README et billet |
