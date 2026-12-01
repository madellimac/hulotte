# Spec : intégration d'Odatix dans hulotte

État : **validée dans ses grandes lignes par Camille** (2026-11-19), puis mise à jour après un premier essai réel
d'Odatix 4.0.0 avec Vivado 2023.1 sur d7010‑cl (2026-11-19, voir « Essai réel »). **Phase 1 implémentée**
(`synth add`, 2026-11-19) **phase 1 bis implémentée** (`mark_verified`, `synth status`, 2026-11-20) et **phase 1 ter implémentée** (`synth run`,
2026-11-20) et **phase 2 implémentée** (`synth report`, et `-o` par défaut pour `synth run`, 2026-12-01).

## Décisions

- [x] D1. **Hulotte lance Odatix** (`hulotte synth run`). Un concepteur qui synthétise fait tourner hulotte sur une machine qui a les outils de synthèse : hulotte, Odatix et l'outil sont sur la même machine.
- [x] D2. Outil et cible par défaut : Vivado, `xc7a100t-csg324-1` (Nexys A7).
- [x] D3. Enveloppe registrée des entrées‑sorties (`--wrap-io`) activée par défaut.
- [x] D4. Témoin de vérification : **l'empreinte est écrite par le test lui‑même** (`check_hw`) quand il passe, grâce à une méthode de l'adaptateur Verilator. `synth run` refuse de synthétiser un RTL modifié depuis la vérification, sauf avec `--force`. Pas de commande `synth verify`.
- [x] D5. Pour le concours, le classement combinera cycles et Fmax ou surface : la phase 2 (rapport) est prioritaire.
- [x] D6. `synth run --synth-only` arrête Odatix après la synthèse (`--until synthesis`), sans placement-routage (Camille, 2026-11-19).
- [x] D7. Le rapport affiche une Fmax estimée depuis une synthèse à fréquence fixe, marquée « estimée », quand `fmax` n'a pas été lancé (Camille, 2026-11-19).
- [x] D8. Version minimale d'Odatix : 4.0.0 (Camille, 2026-11-19).
- [x] D9. Les cycles sont enregistrés **par point de fonctionnement** (un Eb/N0, par exemple) : avec un critère d'arrêt, le nombre de cycles dépend du SNR. Le rapport affiche tous les points (Camille, 2026-11-20).
- [x] D10. L'empreinte couvre **tous les `.sv` de `src/hw/`**, sous‑dossiers compris, sauf `src/hw/synth/` : modifier un fichier invalide la vérification de tous les blocs (Camille, 2026-11-20).
- [x] D11. La commande `hulotte update` régénère les fichiers générés d'un projet existant : `CMakeLists.txt`, adaptateurs Verilator et cfunction, avec un registre `.hulotte/generated.json` ; un fichier modifié à la main n'est réécrit qu'avec `--force` (copie `.orig`) (Camille, 2026-11-20 ; fait).
- [x] D12. `synth run` passe `-o` à Odatix par défaut : Odatix saute un job terminé (« cached ») sans regarder le
  RTL (vérifié dans `lib/architecture_handler.py` d'Odatix 4.0.0, pour `fmax` comme pour les fréquences fixes), et
  un bloc modifié puis revérifié garderait les résultats de l'ancien RTL. `--reuse` laisse Odatix sauter ces jobs.
  Camille avait validé « `-o` quand le RTL a changé depuis le dernier lancement » ; cette règle rate le cas d'un
  job ancien à une autre fréquence (RTL A à 100 MHz, RTL B à 150 MHz, puis RTL B à 100 MHz : le job A est
  repris), d'où `-o` toujours (2026-12-01).
- [x] D13. Provenance : `synth/results/hulotte_runs.yml` (fait dans `synth run`) ; le rapport rattache chaque
  résultat au dernier lancement du bloc commencé avant son horodatage Odatix (`yes`, `STALE`, `forced`,
  `unchecked`, `unknown`) et préfère les résultats `yes` (Camille, 2026-12-01).
- [x] D14. Sans `fmax`, la Fmax estimée vient de la plus haute fréquence fixe qui tient la contrainte (marge ≥ 0),
  sinon de la plus basse ; la fréquence est affichée (`est.@100`) (Camille, 2026-12-01).
- [x] D15. `synth/report.yml` est commité : c'est le livrable du candidat (à recouper avec le règlement du
  concours) (Camille, 2026-12-01).
- [x] D16. Le débit est donné en trames par seconde (Fmax ÷ intervalle) ; hulotte ne connaît pas K, le débit
  d'information (× K) est expliqué dans la documentation (Camille, 2026-12-01).

## Objectif

Depuis un projet hulotte, synthétiser avec Odatix un bloc `src/hw/<Bloc>.sv` **dans la configuration qui a été vérifiée** par la simulation Verilator. Ensuite, combiner les cycles mesurés par Verilator avec la Fmax et les ressources mesurées par Odatix.

## Principes

- Aucun code d'Odatix n'est copié dans hulotte, qui écrit des fichiers de configuration et appelle la commande `odatix`. Odatix (GPL‑3.0) reste une dépendance optionnelle (`pip install odatix`, version 4.0.0 au minimum, D8) ; `hulotte doctor` vérifie sa présence et sa version.
- La vérification peut se faire sur une machine (le Mac) et la synthèse sur une autre (un serveur avec Vivado) : l'empreinte est un fichier commité avec le projet. On vérifie, on commite, puis sur le serveur `git pull` et `synth run`.
- Tout ce qui manque se corrige dans hulotte. `istc_challenge_2027` sert de premier exemple.

## Flux d'utilisation

```sh
hulotte synth add    istc_challenge_2027 --name Hamming_decoder_hw   # une fois
build/istc_challenge_2027 check_hw                                   # [PASS] : écrit l'empreinte
hulotte synth run    istc_challenge_2027 --name Hamming_decoder_hw --fmax
hulotte synth report istc_challenge_2027                             # phase 2
```

## Phase 1 : générer l'espace Odatix (`synth add`)

### Commande

```sh
hulotte synth add <projet> --name Hamming_decoder_hw \
        [--tool vivado] [--target xc7a100t-csg324-1] [--wrap-io | --no-wrap-io]
```

- Valeurs par défaut : celles de D2 et D3.
- La commande refuse de continuer si `src/hw/<Bloc>.sv` n'existe pas.
- Elle affiche un aperçu, comme `module add`, et ne réécrit pas un fichier existant sans `--force`.

### Fichiers créés dans le projet

```
synth/
  odatix.yml                                  chemins par défaut, default_tool: vivado
  synth_settings.yml                          architectures: [Hamming_decoder_hw/verified]
  fmax_settings.yml                           architectures: [Hamming_decoder_hw/verified]
  odatix_userconfig/
    architectures/Hamming_decoder_hw/
      _settings.yml
      verified.txt                            configuration vérifiée
    targets/target_vivado.yml                 constraint_file: constraints.xdc, targets: [xc7a100t-csg324-1]
  .gitignore                                  work/, results/
src/hw/synth/Hamming_decoder_hw_synth_top.sv  enveloppe registrée (D3)
```

### `_settings.yml`

Champs tirés de la documentation de référence d'Odatix (architecture settings) :

```yaml
rtl_path: "../src/hw"
top_level_file: "synth/Hamming_decoder_hw_synth_top.sv"   # ou Hamming_decoder_hw.sv avec --no-wrap-io
top_level_module: "Hamming_decoder_hw_synth_top"
clock_signal: "clk"
reset_signal: "reset"
use_parameters: Yes
start_delimiter: "module Hamming_decoder_hw_synth_top #("
stop_delimiter: ") ("
param_target_file: "synth/Hamming_decoder_hw_synth_top.sv"
fixed_freq_synthesis:
  list: [100]                  # fréquences par défaut de synth run, en MHz
fmax_synthesis:
  lower_bound: 50              # bornes de la recherche de Fmax, en MHz
  upper_bound: 500
```

Toutes ces clés sont lues par Odatix 4.0.0 (vérifié dans son code). `reset_active_low` n'est lu que par la
simulation d'Odatix : hulotte ne l'écrit pas. Odatix copie tout le dossier `rtl_path` dans son dossier de
travail avant d'y remplacer les paramètres : `src/hw` reste intact.

Le délimiteur de début est l'en‑tête complet `module <Top> #(`, et non `#(` seul : l'enveloppe instancie le bloc avec `#(`, qui apparaîtrait deux fois. `synth add` vérifie que l'en‑tête apparaît une seule fois, dans le bloc et dans l'enveloppe générée ; un test le vérifie avec `odatix replace`, la commande de remplacement d'Odatix. Un premier essai a montré le piège : un commentaire qui cite l'en‑tête suffit à faire remplacer au mauvais endroit.

### `verified.txt`

C'est le texte exact qu'Odatix insère entre les délimiteurs : les paramètres d'interface du bloc, tels que l'adaptateur C++ les utilise.

```
    parameter int IN_WIDTH  = 6,
    parameter int IN_LANES  = 7,
    parameter int OUT_WIDTH = 1,
    parameter int OUT_LANES = 4
```

Hulotte lit ces valeurs dans l'adaptateur généré `src/custom/<Bloc>.hpp`, qui en est la source de vérité.

### Entrées‑sorties : enveloppe registrée (`--wrap-io`)

La documentation d'Odatix ne dit rien d'une synthèse *out of context*, ni des registres d'entrée‑sortie : les ports du top restent ceux du RTL. Or un bloc nu a deux défauts :

- sur FPGA, les chemins vers les broches faussent la Fmax ;
- un bloc à larges ports (LANES × WIDTH) dépasse vite le nombre de broches. Le CSG324 en a 210, alors que l'exemple Hamming en utilise une cinquantaine.

Hulotte génère donc `src/hw/synth/<Bloc>_synth_top.sv`, qui :

- place un registre sur chaque entrée et chaque sortie, ce qui garde la mesure de Fmax de registre à registre, celle du cœur ;
- reprend les mêmes paramètres et le même en‑tête `#( … ) (`, pour que le remplacement d'Odatix fonctionne.

Dans un premier temps, le nombre de broches n'est pas réduit (pas de sérialisation des ports) : c'est un point à revoir pour les gros blocs.

Ce fichier ne sert qu'à la synthèse. Il est dans un sous‑dossier, `src/hw/synth/`, que le glob CMake de `src/hw` (non récursif) ne voit pas : Verilator ne le compile pas, et les projets existants n'ont pas à changer leur CMake. Odatix, lui, copie `rtl_path` avec ses sous‑dossiers et Vivado lit les `.sv` récursivement (vérifié dans le code d'Odatix 4.0.0).

L'enveloppe enregistre aussi `in_ready` et `out_ready` : c'est un banc de mesure, pas une enveloppe fonctionnelle du flux.

## Phase 1 bis : témoin de vérification (D4, D9, D10)

### Empreinte du RTL, calculée par CMake

Le template du projet calcule, **à la configuration**, l'empreinte de tous les `.sv` de `src/hw/` (sous‑dossiers
compris) sauf `src/hw/synth/` :

- liste triée par chemin ; un manifeste d'une ligne `<sha256>  <chemin>` par fichier ;
- empreinte du RTL = SHA‑256 du manifeste ; `hulotte synth status` fait le même calcul en Python ;
- chaque fichier est ajouté à `CMAKE_CONFIGURE_DEPENDS` : toute modification relance la configuration au
  build suivant, donc l'empreinte compilée est toujours celle du RTL simulé ;
- le résultat va dans `build/hulotte/hulotte_rtl_hash.hpp` (un seul en‑tête par projet, puisque l'empreinte
  couvre tout `src/hw`) : `HULOTTE_PROJECT_DIR`, `HULOTTE_RTL_SHA256`, `HULOTTE_RTL_MANIFEST`.

La spec prévoyait `cmake -E sha256sum` à la compilation ; le calcul à la configuration donne le même résultat
avec moins de mécanique. L'adaptateur inclut l'en‑tête par `__has_include` : dans un projet généré par un
ancien hulotte, `mark_verified` s'arrête avec un message explicite (voir D11).

### Adaptateur Verilator

```cpp
void record_cycle_point(const std::string& condition);  // cycles courants, sous une condition libre
void mark_verified(const std::string& test_name) const;   // écrit synth/verified/<Bloc>.yml
```

- `record_cycle_point` mémorise les statistiques courantes ; `reset_cycle_stats()` ne les efface pas. La
  condition est un texte libre écrit par le test (« Eb/N0 = 6.0 dB ») : hulotte ne sait pas ce qu'est un Eb/N0.
- `mark_verified` écrit tous les points enregistrés, ou les statistiques courantes (condition « all frames »)
  si aucun ne l'a été. Il crée `synth/verified/` s'il manque.

Format du fichier témoin (YAML dont les valeurs sont écrites en JSON, pour être relu sans dépendance) :

```yaml
module: "Hamming_decoder_hw"
test: "check_hw"
date: "2026-11-20T10:42:00"
rtl_sha256: "3f5a..."
rtl_files:
  "src/hw/Hamming_decoder_hw.sv": "9c1e..."
parameters: {"IN_WIDTH": 6, "IN_LANES": 7, "OUT_WIDTH": 1, "OUT_LANES": 4}
cycles:
  - {"condition": "Eb/N0 = 0.0 dB", "frames": 10, "latency_min": 17, "latency_mean": 17, "latency_max": 17, "interval_min": 18, "interval_mean": 18, "interval_max": 18}
```

Le test l'appelle seulement quand il passe :

```cpp
decoder_hw.record_cycle_point("Eb/N0 = 6.0 dB");   // dans la boucle, avant reset_cycle_stats()
if (total_differences == 0)
    decoder_hw.mark_verified("check_hw");
```

### Contrôle : `hulotte synth status <projet>`

Une ligne par bloc de `src/hw/*.sv` ou par fichier témoin :

```
Hamming_decoder_hw  verified        check_hw, 2026-11-20T10:42:00; Eb/N0 = 0.0 dB: latency 17-17, interval 18-18; ...
Other_hw            MODIFIED        check_hw, 2026-11-18T09:00:00; changed since the check: src/hw/Other_hw.sv
Third_hw            never verified
```

`MODIFIED` signale les fichiers changés (grâce à `rtl_files`), un bloc disparu, ou des paramètres de
`verified.txt` différents de ceux du témoin. Code de sortie 1 si un bloc n'est pas vérifié. `synth run`
réutilisera `synth_status` et refusera de lancer Odatix sauf avec `--force` (le rapport signalera alors
« non vérifié »).

Le témoin est déclaratif : il prouve que ce RTL, avec ces paramètres, a passé le test qui a appelé
`mark_verified`, rien de plus.

## Phase 1 ter : lancer Odatix (`synth run`, D1)

```sh
hulotte synth run <projet> [--name <Bloc> ...] [--freq 100 [--freq 200 ...] | --fmax]
                  [--synth-only] [--target <cible> ...] [-j N] [--overwrite] [--force] [--yes]
```

Validé par Camille le 2026-11-20 :

- **Blocs** : `--name`, répétable ; par défaut tous les blocs de `synth/odatix_userconfig/architectures/`.
- **Fréquences** : `--freq` (répétable, `--at` d'Odatix) ou `--fmax` (`odatix fmax`), qui s'excluent ; sans les
  deux, les fréquences de `_settings.yml` (`fixed_freq_synthesis`).
- **Contrôle du témoin** par la même fonction que `synth status` : refus d'un bloc `MODIFIED` ou `never verified`,
  avec la raison, sauf `--force` (avertissement, et run noté « forcé »).
- **Contrôle d'Odatix** : `HULOTTE_ODATIX`, puis le `PATH`, puis l'exécutable voisin du Python qui lance hulotte
  (venv) ; version 4.0.0 au moins (D8). Vivado est contrôlé par Odatix.
- **Commande** affichée, puis lancée dans `synth/` en gardant le terminal (moniteur d'Odatix). La confirmation
  est celle d'Odatix (`-y` seulement avec `--yes`) ; `-E` et `-Q` toujours ; `-t` = `default_tool` de
  `synth/odatix.yml`. Exemple :
  ```sh
  odatix synth -c odatix.yml -t vivado -a Hamming_decoder_hw/verified --at 100 -E -Q
  ```
- **Code de sortie** : celui d'Odatix ; 130 sur Ctrl‑C, avec le rappel que les jobs continuent (sessions
  d'Odatix : `odatix ps`, `odatix stop`).
- **Journal des lancements** `synth/results/hulotte_runs.yml` (ignoré par git) : date, commande, blocs, empreinte
  du RTL, état de chaque bloc, forcé ou non, code de sortie. La phase 2 s'en sert pour marquer « non vérifié »
  un résultat obtenu avec `--force` ou avec un RTL différent de celui du témoin.
- Le flow `standard` de Vivado enchaîne `elaboration`, `synthesis` et `pnr` ; `--synth-only` passe
  `--until synthesis` (D6). Environ 4 minutes par job pour les petits blocs essayés.
- Tests avec un faux `odatix` (`HULOTTE_ODATIX`) qui enregistre ses arguments : aucune synthèse.

## Phase 2 : rapport cycles et Fmax (prioritaire, D5)

Implémenté le 2026-12-01 (D12 à D16). `hulotte synth report <projet>` lit les fichiers témoins (cycles), le
journal des lancements et `synth/results/results_<outil>.yml` (PyYAML, désormais dans `requirements.txt`), puis
affiche une ligne par bloc, cible et point de cycles (D9) :

```
Block               Check     Target             Result  Fmax (MHz)      LUT  Reg  Condition       Latency           Interval  Throughput
Hamming_decoder_hw  verified  xc7a100t-csg324-1  yes     102.3 est.@100  84   118  Eb/N0 = 0.0 dB  17 cy = 166.1 ns  18 cy     5.685 Mframe/s
```

- Cycles : moyenne, avec l'étendue quand elle varie (`16 (15-17) cy`) ; latence en ns = cycles ÷ Fmax ;
  débit = Fmax ÷ intervalle (D16).
- Seuls les enregistrements `fmax_synthesis` et `custom_freq_synthesis` de la configuration `verified` comptent ;
  pour chaque job, l'étape la plus avancée.
- Le même rapport, plus complet (contrôle, empreinte, BRAM, DSP, marge, horodatage), dans `synth/report.yml` (D15).
- `synth run --dry-run` affiche la commande sans lancer Odatix, et `doctor` affiche Odatix (présent, version).
- Tests : `tests/test_synth_report_cli.py`, avec des résultats factices au format v2 (aucune synthèse).

### Où lire les résultats d'Odatix (essai réel)

- Un seul fichier par outil : `synth/results/results_vivado.yml` (`schema: 2`), complété à chaque run.
- Une entrée par job **et par étape** du flow. `meta` identifie l'entrée : `type` (`custom_freq_synthesis`
  pour `synth`), `target`, `architecture`, `configuration`, `tool`, `flow`, `frequency`, `step`
  (`elaboration`, `synthesis`, `pnr`), `_last_step`, `timestamp`.
- `metrics` : `LUT_count`, `LUT_percent`, `Reg_count`, `Reg_percent`, `BRAM_count`, `DSP_count`,
  `Worst_Slack` (ns), `Static_Power`, `Dynamic_Power`, `Total_Power` (W), et après élaboration le nombre
  d'éléments RTL (`RTL_Reg_count`, `RTL_Arith_count`…). Les unités sont dans `units`.
- hulotte prend l'entrée de la dernière étape faite (`_last_step`, ou à défaut `pnr`, puis `synthesis`). Il
  n'analyse pas les rapports bruts de Vivado, qui restent dans
  `synth/work/custom_freq_synthesis/vivado/<cible>/<Bloc>/<config>/<f>MHz/report/`.
- Mesures de l'essai (compteur 8 bits, 100 MHz, `xc7a100t-csg324-1`) : après `pnr`, 9 LUT, 8 registres,
  `Worst_Slack` 7,792 ns, 0,094 W.
- **Sans `odatix fmax`**, une Fmax estimée se déduit d'une synthèse à fréquence fixe :
  Fmax ≈ 1000 / (1000 / f − Worst_Slack) MHz, soit environ 450 MHz pour l'essai. Le rapport l'affiche en
  la marquant « estimée » (D7) ; une Fmax mesurée par `odatix fmax` la remplace quand elle existe.
- `odatix fmax` écrit des entrées de type `fmax_synthesis` dont la métrique `Fmax` (MHz) est lue dans
  `log/frequency_search.log` (`odatix_eda_tools/vivado/metrics.yml` d'Odatix 4.0.0, lu le 2026-12-01 ; pas encore
  essayé sur une vraie synthèse).

## Phase 3 : exploration de paramètres (plus tard, à discuter)

- Les paramètres d'interface (WIDTH, LANES) restent fixes : les changer invalide l'adaptateur et la vérification.
- Les paramètres internes du bloc (parallélisme, pipeline) pourront être explorés avec les `configurations` et `variables` d'Odatix, ou avec `odatix dse`.
- Chaque configuration explorée devrait idéalement repasser par la vérification, ce qui impose que les paramètres internes soient visibles aussi de Verilator. C'est à concevoir.

## Ce qui change dans hulotte

- `hulotte.py` : sous‑commande `synth` avec `add`, `status`, `run` et `report` ; contrôle d'Odatix dans `doctor`.
- `templates/synth/` : `_settings.yml.j2`, `verified.txt.j2`, `target_vivado.yml.j2`, `synth_settings.yml.j2`, `fmax_settings.yml.j2`, `odatix.yml.j2`, `synth_top.sv.j2`, `preview.txt.j2`.
- `templates/verilator/` : méthodes `record_cycle_point` et `mark_verified` de l'adaptateur (fait).
- `templates/project/CMakeLists.txt.j2` : génération de `hulotte_rtl_hash.hpp` (fait). L'enveloppe n'a pas besoin d'y être exclue (`src/hw/synth/`).
- `requirements.txt` : Odatix en dépendance optionnelle, version minimale.
- `tests/` :
  - génération des fichiers, valeurs lues dans l'adaptateur, unicité des délimiteurs ;
  - compilation de l'enveloppe par Verilator en `--lint-only` (rapide, ce n'est pas une synthèse) ;
  - `mark_verified` dans un projet de test, puis `status` avant et après modification du `.sv` ;
  - `run` avec un **faux exécutable `odatix`** placé en tête du PATH, qui enregistre ses arguments et écrit des résultats factices ; refus sans témoin, passage avec `--force` ;
  - `report` sur ces résultats factices ;
  - **aucun test ne lance Odatix ni une synthèse**.
- `README.md` (section « Synthesis with Odatix ») et `CHANGELOG.md`.
- `istc_challenge_2027` : `hulotte update` (D11), puis `hulotte synth add` sur `Hamming_decoder_hw`, `record_cycle_point` par Eb/N0 et `mark_verified` dans `check_hw`. `synth/` (y compris `verified/`) est commité, `work/` et `results/` sont ignorés.

## Hors périmètre

Lancer Odatix à distance (ssh), la synthèse ASIC, Yosys avec nextpnr (pas d'exemple de cible dans la documentation), la réduction du nombre de broches, la phase 3.

## Points ouverts

1. `odatix fmax` : format lu dans le code d'Odatix 4.0.0, jamais essayé sur une vraie synthèse ; le rapport est
   à vérifier sur un premier essai réel, comme l'horodatage des entrées (heure locale du début du lancement).
2. Le placement-routage est fait par défaut, avec de vraies broches : un bloc dont l'enveloppe dépasse les 210
   broches du CSG324 échouera au `pnr`. L'exemple Hamming en utilise une cinquantaine. Pour les gros blocs :
   `--synth-only` (D6), ou réduction des broches (hors périmètre pour l'instant).

Réglés par l'essai du 2026-11-19 : nom et format des résultats de `synth`, synthèse et placement-routage,
présence de Vivado 2023.1 et d'Odatix 4.0.0 sur d7010‑cl, options de la ligne de commande. Réglés par Camille
le même jour : `--synth-only` (D6), Fmax estimée (D7), version minimale (D8).

## Essai réel (2026-11-19, d7010‑cl)

Odatix 4.0.0 dans le venv de hulotte, Vivado 2023.1. Espace créé par `odatix init -y --examples`, puis
`odatix synth -t vivado -a Example_Counter_sv/08bits --at 100 -y -E -j 1 -Q` : un job réussi en 3 min 44 s,
flow `standard` complet (élaboration, synthèse, placement et routage).

## Références (documentation d'Odatix lue le 2026-11-19)

- Architecture settings : <https://odatix.readthedocs.io/en/latest/docs/reference/architecture/>
- Targets : <https://odatix.readthedocs.io/en/latest/docs/reference/targets/>
- Run settings : <https://odatix.readthedocs.io/en/latest/docs/reference/run_settings/>
- Commandes : <https://odatix.readthedocs.io/en/latest/docs/commands/>
- Métriques : <https://odatix.readthedocs.io/en/latest/docs/results/metrics/>
- Dépôt : <https://github.com/jsaussereau/Odatix>
