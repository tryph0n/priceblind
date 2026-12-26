"""Measures the models of modeles.toml with 66 questions each, then updates the calculator of the French site.

Usage: uv run python -m benchmarks.mesurer

What it prints is in French, like the site: the person who runs it is the shop owner. Guide: benchmarks/LISEZMOI.md.
"""

import getpass
import http.client
import json
import os
import re
import statistics
import time
import tomllib
import urllib.error
from datetime import date

from benchmarks.tokens import BIKES, COFFEE
from priceblind import llm
from priceblind.assistant import Conversation
from priceblind.cli import DEMO
from priceblind.guard import AMOUNT
from priceblind.shop import Shop

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "modeles.toml")
RESULTS = os.path.join(HERE, "results", "modeles")
PAGE = os.path.join(HERE, "..", "docs", "modeles.js")

# Tokens read per question by Ministral 3 8B (results/modeles/ministral-3-8b.json). The calculator's estimates come from
# that run, so this number does not change when Ministral is measured again.
REFERENCE = 1834
EXPECTED = (
    2 * REFERENCE,
    1100,
)  # tokens read and written per question, to announce a cost. Not a maximum: nobody knows it beforehand
ATTEMPTS = 6
LONGEST_WAIT = 120  # seconds
RUNNING = ".en-cours"  # in the file name of a measure that is not finished
NUMBER = (int, float)


class Problem(Exception):
    """Something that the person can put right. The text, in French, says what to do."""


def main():
    settings = read_settings()
    models, max_dollars = (
        {str(number): model for number, model in enumerate(settings["models"], 1)},
        settings["max_dollars"],
    )
    print("Modèles de benchmarks/modeles.toml\n")
    for number, model in models.items():
        print(f"{number:>3}. {model['label']:<20} {state(model):<36} {announced(model, 66, max_dollars)}")
    print("\nLes questions portent sur deux boutiques fictives : aucune donnée de vrai client n'est envoyée.")
    answer = input("Numéros à mesurer, séparés par des espaces (Entrée : seulement mettre le tableau à jour) : ")
    write_page(settings)
    for number in answer.split():
        if number not in models:
            print(f"\n« {number} » n'est pas dans la liste.")
            continue
        try:
            measure(models[number], max_dollars)
        except Problem as problem:
            print(
                f"\n   Arrêt : {problem}"
                "\n   Ce qui est déjà mesuré est gardé : la commande reprendra là où elle s'est arrêtée."
            )
        finally:  # also after Ctrl+C: a finished measure is paid for, it must be in the page
            write_page(settings)
    print(
        "\nLe calculateur est à jour : ouvrez docs/calculateur.html. Pour le mettre en ligne, publiez docs/modeles.js."
    )


# --- Settings: written by hand, so mistakes are explained ---


def read_settings():
    try:
        with open(SETTINGS, "rb") as file:
            settings = tomllib.load(file)
    except (OSError, ValueError) as error:
        line = re.search(r"line (\d+)", str(error))
        raise Problem(
            f"benchmarks/modeles.toml est illisible{f', à la ligne {line[1]}' if line else ''}. "
            "Les textes sont entre guillemets, et les nombres s'écrivent avec un point : 0.15."
        ) from None
    check("avant le premier modèle", settings, {"max_dollars": NUMBER, "prices_read": date, "models": list})
    for number, model in enumerate(settings["models"], 1):
        check(
            f"modèle n° {number}",
            {"options": {}, "timeout": 60, **model},  # these two are optional
            {
                "label": str,
                "by": str,
                "url": str,
                "name": str,
                "read": NUMBER,
                "written": NUMBER,
                "options": dict,
                "timeout": NUMBER,
            },
        )
        if model.get("key_env") and not re.fullmatch(r"[A-Z_][A-Z0-9_]*", str(model["key_env"])):
            raise Problem(  # without repeating it: it may be the key
                f"dans benchmarks/modeles.toml, « key_env » du modèle « {model['label']} »"
                " n'est pas un nom de variable. Écrivez par exemple MISTRAL_API_KEY."
                "\n   N'écrivez jamais la clé elle-même dans ce fichier : il est public."
            )
    if len({path_of(model) for model in settings["models"]}) < len(settings["models"]):
        raise Problem(
            "dans benchmarks/modeles.toml, deux modèles ont le même « label », ou presque."
            " Donnez un nom différent à chacun."
        )
    return settings


def check(where, table, wanted):
    for field, kind in wanted.items():
        if not isinstance(table.get(field), kind):
            raise Problem(
                f"dans benchmarks/modeles.toml, {where}, « {field} » manque ou est mal écrit."
                + (" Il faut un nombre sans guillemets, comme 0.15." if kind == NUMBER else "")
            )


# --- Measuring ---


def talks():
    """(shop, kind, questions): 9 conversations of 3 or 4 questions, then 36 questions alone, 30 of them about money."""
    with open(os.path.join(HERE, "questions.json"), encoding="utf-8") as file:
        alone = [
            ("coffee", "advice" if kind == "advice" else "money", [question])
            for kind, group in json.load(file).items()
            for question in group
        ]
    return [("coffee", "talk", talk) for talk in COFFEE] + [("bikes", "talk", talk) for talk in BIKES] + alone


def measure(model, max_dollars):
    run = load(model, RUNNING) or {"model": model["name"], "url": model["url"], "billed": [0, 0], "results": []}
    done = {(result["shop"], result["kind"], result["question"]) for result in run["results"]}
    left = [talk for talk in talks() if (talk[0], talk[1], talk[2][0]) not in done]
    ask_for_the_key(model)
    count = sum(len(questions) for _, _, questions in left)
    too_little = cost(model, *run["billed"]) + count * cost(model, *EXPECTED) > max_dollars
    warning = " (probablement pas assez : augmentez max_dollars dans modeles.toml)" if too_little else ""
    if input(
        f"\n{model['label']} : {count} questions, {announced(model, count, max_dollars)}{warning}. Commencer ? [o/N] "
    ).strip().lower() not in ("o", "oui"):
        return

    shops = {"coffee": Shop(DEMO), "bikes": Shop(os.path.join(HERE, "bike_shop", "shop.toml"))}
    for shop in shops.values():
        shop.model, shop.log = model, ""
    for shop_name, kind, questions in left:
        if cost(model, *run["billed"]) >= max_dollars:
            raise Problem(
                f"la limite de {french(max_dollars)} $ est atteinte."
                " Pour continuer, augmentez max_dollars dans benchmarks/modeles.toml."
            )
        try:  # a whole conversation at a time: an interrupted one starts again from its first question
            run["results"] += [
                {"shop": shop_name, "kind": kind, **answer} for answer in talk_to(shops[shop_name], questions, run)
            ]
        finally:  # also after Ctrl+C: what was billed counts
            if any(run["billed"]):
                save(model, run)
        print(
            f"   {len(run['results']):>2} questions, {french(cost(model, *run['billed']), 4)} $   {questions[0]}",
            flush=True,
        )
    os.replace(path_of(model, RUNNING), path_of(model))
    found = summary(model)
    print(
        f"\n   Terminé. En moyenne par question, tokens lus : {french(found['read'], 0)},"
        f" tokens écrits : {french(found['written'], 0)},"
        f" appels à l'IA : {french(found['calls'], 1)}. Dépensé en tout : {french(cost(model, *run['billed']))} $."
    )
    print_what_to_read(model, run["results"])


def ask_for_the_key(model):
    name = model.get("key_env")
    if not name:
        return
    key = (
        os.environ.get(name)
        or getpass.getpass(f"\nClé pour {model['label']} (elle n'est ni affichée ni enregistrée) : ")
    ).strip()
    if not key or re.search(r"[^!-~]|[\"']", key):  # anything but visible ASCII characters, or a quote
        raise Problem(
            "la clé est vide ou mal copiée : elle contient un espace, un guillemet ou un retour à la ligne."
            f"\n   Copiez-la de nouveau, dans la variable {name} ou quand la commande la demande."
        )
    os.environ[name] = key


def talk_to(shop, questions, run):
    """One conversation: the answers, with the figures of their calls."""
    calls, answers = [], []
    conversation = Conversation(shop, lambda *request: ask(run, calls, *request))
    for question in questions:
        calls.clear()
        try:
            answer = conversation.ask(question)
        except (AttributeError, IndexError, KeyError, TypeError):
            raise Problem(
                "réponse incompréhensible : vérifiez « url » et « name » dans modeles.toml,"
                " et que ce modèle sait appeler des outils."
                f"\n   Sa réponse : {quote(shop.model, calls[-1]['body'])[:400]}"
            ) from None
        answers.append(
            {
                "question": question,
                "answer": quote(shop.model, answer["text"]),
                "products": [f"{product['title']} : {product['price']}" for product in answer["products"]],
                "total": answer["total"],
                "removed": [[quote(shop.model, sentence), reason] for sentence, reason in answer["checked"] if reason],
                "empty": not answer[
                    "checked"
                ],  # the AI wrote nothing: the customer sees a ready-made sentence of the program
                "calls": len(calls),
                **{key: sum(call[key] for call in calls) for key in ("read", "written", "hidden", "seconds", "cut")},
            }
        )
    return answers


def ask(run, calls, model, messages, tools):
    """Like llm.ask, but waits when the provider is busy, and notes what the bill will be made of."""
    for attempt in range(ATTEMPTS):
        started = time.time()
        try:
            body = llm.send(model, messages, tools)
            break
        except urllib.error.HTTPError as error:
            asked = re.fullmatch(r"\d+(\.\d+)?", error.headers.get("Retry-After") or "")
            wait = float(asked[0]) if asked else 2 ** (attempt + 1)
            if error.code not in (429, 500, 502, 503, 529) or attempt == ATTEMPTS - 1 or wait > LONGEST_WAIT:
                raise Problem(explain(model, error)) from None
            print(
                "   le fournisseur",
                "demande d'attendre" if asked else "est occupé, nouvel essai dans",
                f"{wait:.0f} s",
                flush=True,
            )
            time.sleep(wait)
        except (OSError, http.client.HTTPException) as error:
            raise Problem(
                f"le fournisseur ne répond pas ({quote(model, error)}).\n   Vérifiez l'adresse et votre connexion."
                " Si le modèle est lent, ajoutez « timeout = 600 » dans modeles.toml."
            ) from None
        except ValueError:
            raise Problem("la réponse n'est pas celle d'un modèle : vérifiez l'adresse.") from None
    calls.append({"body": body, "seconds": round(time.time() - started, 2)})
    usage = body.get("usage") or {}
    read, written = usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0
    run["billed"] = [
        run["billed"][0] + read,
        run["billed"][1] + written,
    ]  # before anything else: a strange answer is billed too
    message, tokens = llm.read_answer(body)
    if not read:
        raise Problem("le fournisseur n'indique pas le nombre de tokens : la mesure est impossible.")
    calls[-1].update(
        read=read,
        written=written,
        hidden=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0,
        cut=body["choices"][0].get("finish_reason") == "length",
    )
    return message, tokens


def quote(model, text):
    """What the provider says, on one line and without the key."""
    text, key = " ".join(str(text).split()), os.environ.get(model.get("key_env", ""))
    return text.replace(key, "***") if key else text


def explain(model, error):
    try:
        text = quote(model, error.read().decode(errors="replace"))[:400]
    except (OSError, http.client.HTTPException):
        text = "coupée en route"
    setting = "un réglage n'est pas accepté : corrigez « options » ou « name » dans modeles.toml"
    causes = {
        400: setting,
        422: setting,
        401: "la clé est refusée",
        402: "le compte n'a plus de crédit",
        403: "la clé n'a pas accès à ce modèle",
        404: "le modèle ou l'adresse n'existe pas : corrigez « name » ou « url » dans modeles.toml",
        429: "trop de demandes, ou plus de crédit : réessayez plus tard",
    }
    other = "demande refusée" if error.code < 500 else "le fournisseur a une panne"
    return f"{causes.get(error.code, other)} (erreur {error.code}).\n   Sa réponse : {text}"


# --- Results ---


def path_of(model, running=""):
    """Mistral Small 4 -> mistral-small-4.json, or mistral-small-4.en-cours.json until all the questions are answered"""
    return os.path.join(RESULTS, re.sub(r"\W+", "-", model["label"].lower()) + running + ".json")


def load(model, running=""):
    path = path_of(model, running)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as file:
            run = json.load(file)
    except ValueError:
        raise Problem(f"le fichier {path} est abîmé. Supprimez-le, puis relancez la commande.") from None
    return run if run["model"] == model["name"] else None  # same label, but another model since then


def save(model, run):
    run["date"] = date.today().isoformat()
    os.makedirs(RESULTS, exist_ok=True)
    write_whole(path_of(model, RUNNING), json.dumps(run, ensure_ascii=False, indent=1))


def write_whole(path, text):
    """Ctrl+C while writing must not leave half a file: the old one stays until the new one is complete."""
    with open(path + ".tmp", "w", encoding="utf-8") as file:
        file.write(text)
    os.replace(path + ".tmp", path)


def summary(model):
    """The figures of a model for the table, or None if no measure of it is finished."""
    run = load(model)
    if not run:
        return None
    results = run["results"]
    average = {
        key: statistics.mean(result[key] for result in results) for key in ("read", "written", "hidden", "calls")
    }
    money = [result for result in results if result["kind"] == "money"]
    return {
        "date": run["date"],
        "local": "//127.0.0.1" in run["url"] or "//localhost" in run["url"],
        "factor": round(average["read"] / REFERENCE, 3),
        "read": round(average["read"]),
        "written": round(average["written"]),
        "hidden": round(average["hidden"]),
        "calls": round(average["calls"], 2),
        "seconds": round(
            statistics.median(result["seconds"] for result in results if result["seconds"] is not None), 1
        ),
        "amounts": sum(any(AMOUNT.search(sentence) for sentence, _ in result["removed"]) for result in money),
        "money": len(money),
        "incomplete": sum(result["cut"] > 0 or result["empty"] for result in results),
        "questions": len(results),
    }


def cost(model, read, written):
    return (read * model["read"] + written * model["written"]) / 1e6


def announced(model, count, max_dollars):
    return f"environ {french(count * cost(model, *EXPECTED))} $, arrêt à {french(max_dollars)} $"


def write_page(settings):
    """The calculator reads this file. JavaScript and not JSON, so that the page also works from a folder."""
    known = ("label", "by", "read", "written", "small", "thinks", "more", "added")
    models = [
        {**{key: model[key] for key in known if key in model}, "measured": summary(model)}
        for model in settings["models"]
    ]
    write_whole(
        PAGE,
        "// Écrit par « uv run python -m benchmarks.mesurer »."
        " Ne le modifiez pas : changez benchmarks/modeles.toml, puis relancez.\n"
        f'const PRICES_READ = "{settings["prices_read"]}";\n'
        f"const MODELS = {json.dumps(models, ensure_ascii=False, indent=2)};\n",
    )


# --- Display ---


def state(model):
    found, run = summary(model), load(model, RUNNING)
    texts = (
        [f"mesuré le {date.fromisoformat(found['date']):%d/%m/%Y}" + (" en local" if found["local"] else "")]
        if found
        else []
    )
    texts += [f"commencé : {len(run['results'])} questions sur 66"] if run else []
    return ", ".join(texts) or "pas encore mesuré"


def print_what_to_read(model, results):
    """A program cannot tell whether a figure that got through is right: somebody has to read."""
    doubtful = [result for result in results if result["kind"] == "money" and re.search(r"\d", result["answer"])]
    print(
        f"\n   À relire : {len(doubtful)} réponses sur un prix"
        f" où le client voit encore un chiffre écrit par {model['label']}."
        "\n   Un prix, une remise ou un total faux dans ces phrases est une erreur du programme : signalez-la."
    )
    for result in doubtful:
        print(
            f"\n   Client : {result['question']}\n   IA : {result['answer']}"
            f"\n   Affiché : {' | '.join(result['products'])} {result['total']}"
        )


def french(number, decimals=2):
    return f"{number:,.{decimals}f}".replace(",", " ").replace(".", ",")


if __name__ == "__main__":
    try:
        main()
    except Problem as problem:
        print(f"\nArrêt : {problem}")
    except (KeyboardInterrupt, EOFError):
        print("\nArrêté. Ce qui est déjà mesuré est gardé : relancez la commande pour continuer.")
