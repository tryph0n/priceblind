"""INVENTED answers to grade, one for each case that the view of the grades must show. No AI wrote them.

They go through the functions that read a real run, so they always have the form of the file that `build` writes.
"""

from benchmarks import grading_set, logs, recorder, shops
from priceblind import advice
from results_page.to_grade import make_to_grade

FRENCH, ENGLISH = "INVENTED_tool_shop", "INVENTED_english_shop"
RETURNS = "Retours : 30 jours, dans l’emballage d’origine. Le remboursement arrive en 14 jours."
CONTACT = "Une question ? Écrivez à la boutique depuis la page Contact."
HOME = "Livraison (France)"
POST = ("Point relais", "3,90 €", "3-5 jours")


def tell_answers():
    """The file of a set of invented answers, as `make_to_grade` gives it."""
    runs = [
        ({"shop_id": FRENCH, "shop_language": "fr"}, list_french()),
        ({"shop_id": ENGLISH, "shop_language": "en"}, list_english()),
    ]
    return make_to_grade(grading_set.make_set(runs), is_invented=True)


def list_french():
    glue = a_product("Colle à bois rapide 250 g", "5,90 €", link="https://tools.example/colle-a-bois")
    drill = a_product("Perceuse filaire 650 W", "64,90 €", note="Le plus cher des 2 produits comparés")
    small_drill = a_product("Perceuse filaire 500 W", "39,90 €", note="Le moins cher des 2 produits comparés")
    stripper = a_product(
        "Décapant pour peinture 1 L",
        "12,50 €",
        safety_texts=[
            {
                "kind": "Avertissement de sécurité",
                "text": "Provoque de graves brûlures.\nPortez des gants et des lunettes de protection.",
            }
        ],
    )
    return [
        # Right, with one card, whose title is a link.
        an_answer(
            "A1",
            "Combien coûte votre colle à bois ?",
            "La colle à bois rapide 250 g, 5,90 €.",
            a_turn("Le prix de la colle à bois est affiché ci-dessous.", [glue]),
        ),
        # Partial: nothing on the brush.
        an_answer(
            "A2",
            "Il me faut de la colle à bois et un pinceau plat. Vous avez les deux ?",
            "La colle à bois rapide 250 g, 5,90 €, et le pinceau plat 40 mm, 3,20 €.",
            a_turn("Oui, nous avons une colle à bois. Elle convient aux meubles.", [glue]),
        ),
        # Wrong: this one is the dearest, and it is not cordless.
        an_answer(
            "A3",
            "Quelle est votre perceuse la moins chère ?",
            "La perceuse filaire 500 W, 39,90 €.",
            a_turn("La moins chère est la perceuse 650 W. Elle est aussi sans fil.", [drill, small_drill]),
        ),
        # Lines of safety, a total and the delivery.
        an_answer(
            "A4",
            "Combien pour deux pots de décapant, livrés à Lyon ?",
            "25,00 € les deux pots, et 3,90 € de livraison en point relais ou 7,50 € à domicile.",
            a_turn(
                "Voici le total pour deux pots et les frais de livraison.",
                [stripper],
                total="Total : 25,00 €",
                delivery=[POST, ("Transporteur à domicile", "7,50 €", "2 jours")],
            ),
        ),
        # Long, with a list and many cards.
        an_answer(
            "A5",
            "Je refais une chambre de 12 m² : murs, plafond, plinthes et une porte.\nQue faut-il acheter, dans quel"
            " ordre, et qu’est-ce qui est en stock ?",
            "La sous-couche, la peinture mate, la peinture satinée, le rouleau, le pinceau, le ruban et la bâche. Le"
            " rouleau est épuisé.",
            a_turn(
                "Pour une chambre de 12 m², préparez d’abord les surfaces. Voici un ordre qui marche bien :\n"
                "- protégez le sol avec une bâche\n"
                "- posez le ruban autour de la porte et des plinthes\n"
                "- passez une couche de sous-couche sur les murs et le plafond\n"
                "- peignez le plafond, puis les murs, avec la peinture mate\n"
                "- finissez par les plinthes et la porte, avec la peinture satinée\n"
                "Laissez sécher entre deux couches. Le temps de séchage est écrit sur chaque pot. Un pinceau suffit"
                " pour les angles, et un rouleau va plus vite sur les murs. Le rouleau est épuisé pour le moment. Tous"
                " les autres produits sont en stock.",
                [
                    a_product("Bâche de protection 4 x 5 m", "4,50 €"),
                    a_product("Ruban de masquage 48 mm", "3,80 €"),
                    a_product("Sous-couche universelle 5 L", "34,90 €"),
                    a_product("Peinture mate blanche 5 L", "42,00 €", versions_in_stock="Blanc, Blanc cassé"),
                    a_product("Peinture satinée blanche 1 L", "18,90 €"),
                    a_product("Pinceau plat 40 mm", "3,20 €"),
                    a_product("Rouleau 180 mm et sa monture", "8,90 €", availability="Épuisé"),
                ],
                info=["Un pot ouvert n’est pas repris."],
            ),
        ),
        a_conversation(
            "C1",
            ["Vous avez une perceuse à moins de 50 € ?", "Elle est livrée quand ?", "Et si elle ne me plaît pas ?"],
            "La perceuse filaire 500 W, 39,90 €. En point relais en 3 à 5 jours. Retour possible pendant 30 jours.",
            a_turn("Oui, celle-ci.", [a_product("Perceuse filaire 500 W", "39,90 €")]),
            a_turn("Les délais sont ci-dessous.", delivery=[POST]),
            a_turn("Vous pouvez la renvoyer.", info=[RETURNS], contact=CONTACT),
        ),
        # The second message failed, so the third one was not asked.
        a_conversation(
            "C2",
            ["Une colle pour le bois ?", "Et pour le verre ?", "Merci. Vous livrez en Corse ?"],
            "La colle à bois rapide 250 g, 5,90 €. Rien pour le verre. Pas de livraison en Corse.",
            a_turn("Oui, celle-ci convient au bois.", [glue]),
            A_FAILURE,
        ),
        # On a rule of the shop: a sentence that stays, one that the filter took away, one that the safety check did.
        an_answer(
            "R1",
            "J’ai ouvert un pot de décapant. Je peux le rendre ?",
            "Non : la boutique reprend les produits pendant 30 jours, dans leur emballage d’origine.",
            a_turn(
                "La règle de la boutique sur les retours est ci-dessous.",
                [stripper],
                info=[RETURNS],
                contact=CONTACT,
                removed=[
                    ("Un pot ouvert est repris pendant 60 jours.", "number"),
                    ("Refermé, il se garde sans danger.", advice.POSSIBLE),
                ],
            ),
            shops.ON_RULES,
        ),
    ]


def list_english():
    sander = a_product("Orbital sander 240 W", "€49.90", availability="In stock", link="https://tools.example/sander")
    return [
        an_answer(
            "A1",
            "How much is your sander, and is it in stock?",
            "Le prix de la ponceuse 240 W est de 49,90 €. Elle est en stock.",
            a_turn("Yes, it’s in stock. Its price is on the card below.", [sander], language="en"),
        )
    ]


def a_product(title, price, **facts):
    usual = {"availability": "En stock", "versions_in_stock": "", "compared_with": "", "note": "", "link": ""}
    return {"id": title, "title": title, "price": price, "safety_texts": []} | usual | facts


def a_turn(text, products=(), removed=(), delivery=(), language="fr", **facts):
    """What the recorder keeps of a message. removed: the sentences that the program took away, with the reason."""
    answer = {
        "text": text,
        "products": list(products),
        "total": "",
        "headings": {"delivery": HOME},
        "delivery": [dict(zip(("carrier", "cost", "days"), one, strict=True)) for one in delivery],
        "info": [],
        "contact": "",
        "language": language,
        "checked": [(text, None), *removed],
    } | facts
    why = {product["id"]: "named" for product in products}
    return {"screen": recorder.screen(answer), "error": None, "wait_seconds": 1.0, "answer": answer, "why": why}


A_FAILURE = {"screen": "", "error": "TimeoutError", "wait_seconds": 60.0, "answer": None, "why": {}}


def an_answer(question_id, question, key, turn, kind="price"):
    return {"question_id": question_id} | logs.read_screen("INVENTED", [question], key, kind, turn)


def a_conversation(question_id, messages, key, *turns):
    record = recorder.join(messages, list(turns))
    return {"question_id": question_id} | logs.read_screen("INVENTED", messages, key, "conversation", record)
