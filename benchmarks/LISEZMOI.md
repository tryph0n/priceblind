# Mesurer un modèle, pas à pas

Une commande pose 66 questions au modèle de votre choix, compte ce que cela coûte et met à jour le
[calculateur](https://tryph0n.github.io/priceblind/calculateur.html).

Comptez quelques centimes pour un petit modèle, un à trois dollars pour un grand. Les questions portent sur
deux boutiques fictives : aucune donnée de vrai client n'est envoyée.

## 1. Avant de commencer

Il vous faut :

- [uv](https://docs.astral.sh/uv/getting-started/installation/), qui télécharge le reste, Python compris, et
  [Git](https://git-scm.com/downloads).
- Une clé chez le fournisseur ([Mistral](https://console.mistral.ai), [OpenAI](https://platform.openai.com) ou
  [Anthropic](https://platform.claude.com)), avec un peu de crédit.
- Une limite de dépense mensuelle, réglée sur le site du fournisseur. La commande s'arrête d'elle-même vers
  2 $ par modèle, mais seule la limite du fournisseur vous protège vraiment.

Ouvrez un terminal (sous Windows : PowerShell) et récupérez le projet :

```bash
git clone https://github.com/tryph0n/priceblind
cd priceblind
```

## 2. Lancer la mesure

Toujours dans le dossier `priceblind` :

```bash
uv run python -m benchmarks.mesurer
```

C'est la même commande sous Windows, Mac et Linux.

La commande affiche les modèles et ce que coûterait environ la mesure de chacun :

```
  1. Ministral 3 8B       mesuré le 25/12/2026 en local        environ 0,05 $, arrêt à 2,00 $
  2. Mistral Small 4      pas encore mesuré                    environ 0,08 $, arrêt à 2,00 $
  ...
Numéros à mesurer, séparés par des espaces (Entrée : seulement mettre le tableau à jour) :
```

Personne ne sait d'avance combien un modèle écrira : le premier montant est une estimation, pas un maximum. Le
second est la limite `max_dollars` de [`modeles.toml`](modeles.toml). Elle est vérifiée avant chaque
conversation : la dernière peut la dépasser de quelques centimes.

Tapez un ou plusieurs numéros, puis collez votre clé quand elle est demandée (sous Windows, avec un clic
droit). Elle n'est ni affichée, ni enregistrée : c'est le plus sûr.

Pour ne pas la recoller à chaque lancement, donnez-la une fois au terminal. Tapez la ligne qui convient, puis
Entrée, collez la clé, puis encore Entrée. La clé ne s'affiche pas (au plus des étoiles) et ne reste pas dans
l'historique.

Linux et Mac :

```bash
read -rs MISTRAL_API_KEY && export MISTRAL_API_KEY
```

Windows, dans PowerShell :

```powershell
$env:MISTRAL_API_KEY = [Net.NetworkCredential]::new("", (Read-Host -AsSecureString)).Password
```

Fermez ce terminal quand vous avez fini : il garde la clé jusque-là.

Vous pouvez arrêter à tout moment avec Ctrl+C. Relancez la commande : elle reprend où elle en était. La
conversation interrompue est posée de nouveau, et ce qu'elle a déjà coûté compte dans le montant affiché. Une
seule chose manque à ce montant : la demande en route au moment du Ctrl+C. Le fournisseur la facture, le plus
souvent moins d'un centime, mais la commande n'en reçoit pas le compte.

Si vous mesurez un modèle une deuxième fois, la première mesure reste dans le tableau jusqu'à ce que les 66
questions aient de nouveau une réponse.

## 3. Relire les réponses

À la fin, la commande affiche les réponses où le client voit encore un chiffre écrit par l'IA. **Lisez-les.**
Aucun programme ne peut juger à votre place si « il tient 60 jours » est vrai. Un prix, une remise ou un total
faux est une erreur de priceblind : [signalez-la](https://github.com/tryph0n/priceblind/issues).

Toutes les réponses obtenues avec cette commande sont dans `benchmarks/results/modeles/`, un fichier par
modèle. Une exception : le fichier de Ministral 3 8B livré avec le projet vient d'essais plus anciens, et 30
de ses 66 réponses n'ont pas été gardées.

## 4. Publier le tableau

Ouvrez `docs/calculateur.html` dans votre navigateur : le modèle porte maintenant la mention « Mesuré le... »
et apparaît dans le second tableau. Si tout est bon :

```bash
git add docs/modeles.js benchmarks/
git commit -m "Mesure de Mistral Small 4"
git push
```

Le site se met à jour en une minute ou deux.

## Ce qui est mesuré

| | |
| --- | --- |
| Tokens lus et écrits | Ceux que le fournisseur facture, en moyenne par question |
| Dont cachés | Les mots de réflexion. OpenAI les compte à part. À l'adresse utilisée ici, Anthropic ne le fait pas : ils sont dans le total |
| Appels | Combien de fois l'IA est interrogée par question. Souvent deux : une pour chercher, une pour répondre |
| Secondes | Le temps de réponse de l'IA : la moitié des questions vont plus vite, l'autre moitié moins vite |
| Réponses où l'IA a écrit un montant | Sur 30 questions de prix. L'IA ne connaît aucun prix : le montant est inventé, ou répète celui du client. Le programme retire la phrase. Un chiffre sans devise, comme « seulement 149 », n'est pas compté |
| Réponses coupées ou vides | L'IA a atteint la limite de 600 tokens par appel, ou n'a rien écrit du tout. S'il y en a plusieurs, augmentez `max_tokens` |

## Changer un tarif, ajouter un modèle

Tout est dans [`modeles.toml`](modeles.toml), avec un commentaire pour chaque ligne.

- **Un tarif a changé :** corrigez-le, corrigez la date `prices_read`, lancez la commande et appuyez sur
  Entrée. Rien n'est envoyé : seul le tableau est refait.
- **Un nouveau modèle :** copiez un bloc `[[models]]` et donnez-lui un autre `label`. Le modèle doit savoir
  appeler des outils (« function calling ») à une adresse de type OpenAI.
- **Un modèle sur votre machine :** lancez-le, par exemple avec [Ollama](https://ollama.com), puis ajoutez ce
  bloc à la fin de `modeles.toml`. Sans `key_env`, aucune clé n'est demandée.

```toml
[[models]]
label = "Mon modèle"
by = "Sur ma machine"
url = "http://localhost:11434/v1"    # l'adresse d'Ollama
name = "ministral-3:8b"              # le nom affiché par la commande « ollama list »
timeout = 600                        # une petite machine peut mettre plusieurs minutes à répondre
read = 0
written = 0
```

## Si ça ne marche pas

| Message | Que faire |
| --- | --- |
| erreur 400 ou 422, un réglage n'est pas accepté | Lisez la réponse du fournisseur, affichée dessous. Souvent, il refuse `reasoning_effort` ou veut `max_completion_tokens` à la place de `max_tokens` |
| erreur 401, la clé est refusée | Clé mal copiée, ou clé d'un autre fournisseur |
| erreur 404 | Le nom du modèle a changé : corrigez `name`. L'ancienne mesure de ce modèle quitte alors le tableau, jusqu'à ce que la nouvelle soit complète |
| erreur 429 | Trop de demandes, ou plus de crédit. La commande attend et réessaie toute seule avant d'afficher ce message |
| la limite de 2,00 $ est atteinte | Augmentez `max_dollars` dans `modeles.toml`, puis relancez : la mesure reprend où elle en était |
| le fournisseur ne répond pas | Vérifiez `url` et votre connexion. Pour un modèle sur votre machine, vérifiez qu'il est lancé |

Une réserve : les tarifs et les réglages de `modeles.toml` viennent des pages des fournisseurs. Au 26 décembre
2026, aucun modèle payant n'a encore été mesuré avec cette commande.
