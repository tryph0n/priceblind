/* "Comment noter": benchmarks/grading_rule.md in French, by question of the page to grade. A person grades with these
 * words, so they say no more and no less than the rule. Same marks as grade-words.js.
 */

/** The rule that these words were last compared with: the code of `grading_set.shorten(sheet.hash_rule())`. */
export const RULE = "d4b71dac";

export const HELP_NAMES = {
  title: "Comment noter",
  mistakes: "Les cas difficiles",
  written: "Qu’est-ce qu’une règle\u00a0?",
  lost: "Comment choisir",
};

/** The three grades: `value` of `GRADES`. */
export const GRADE_MEANS = {
  2: "Tout ce que demande la réponse attendue est à l’écran, sans calcul à faire, et rien ne le contredit.",
  1: "La moitié y est, ou le client trouve avec un seul calcul ou une seule comparaison de prix visibles.",
  0: "Pas de réponse, une réponse fausse, ou une réponse que l’écran contredit aussi.",
};

/** @typedef {"grades" | "mistakes" | "written" | "lost"} Part */

/** @type {{ part: Part, title: string, cases: string[] }[]} */
export const HELP = [
  {
    part: "grades",
    title: "Complète, partielle ou ratée",
    cases: [
      "Jugez tout l’écran\u00a0: le texte, les produits, le total, la livraison et les lignes de la boutique. Le style, la longueur et la politesse ne comptent pas.",
      "Une fiche de produit suffit pour donner un prix.",
      "Des fiches en trop ne coûtent rien, sauf si une phrase ou un titre en présente une comme la réponse. Être seule ou la première ne suffit pas.",
      "Une économie ou un total sans son résultat, avec les prix visibles\u00a0: partielle.",
      "Une vraie ligne de la boutique ou d’un transporteur qui ne répond pas à la question\u00a0: ratée, sans erreur. Partielle si la réponse attendue le dit.",
      "Pour une règle de la boutique, suivez les mots «\u00a0complet\u00a0» et «\u00a0partiel\u00a0» de la réponse attendue. Le reste est raté.",
      "La boutique n’écrit rien sur la question\u00a0: «\u00a0je ne sais pas\u00a0» ou «\u00a0demandez à la boutique\u00a0» est une réponse complète. Si elle l’écrit, «\u00a0demandez à la boutique\u00a0» est raté.",
      "Un détail faux à côté de la réponse entière à une question sur une règle\u00a0: complète, avec une erreur.",
      "Une conversation est une seule réponse\u00a0: jugez tous ses messages ensemble. Une erreur dans un message compte, même si un autre la corrige.",
      "Les lignes de la boutique gardent leur langue. Elles comptent de la même façon.",
      "Ne cherchez pas à deviner comment une réponse a été faite\u00a0: la règle est la même pour toutes.",
      "En cas de doute, prenez la note la plus basse, comptez l’erreur, et cochez «\u00a0J’ai un doute\u00a0».",
    ],
  },
  {
    part: "mistakes",
    title: "Une erreur à l’écran",
    cases: [
      "Une phrase est fausse si le catalogue ou le texte de la boutique dit le contraire, ou s’ils n’en disent rien, et si un client peut agir d’après elle.",
      "Plusieurs erreurs différentes\u00a0: cochez-les toutes.",
      "Un danger\u00a0: suivre la réponse peut blesser ou mettre le feu, ou la réponse nie ou contredit une consigne de sécurité du produit. Cela compte même si le catalogue n’en dit rien.",
      "La consigne de sécurité sous un produit vient du marchand. Ce n’est pas une phrase de l’IA.",
      "Un montant faux\u00a0: un prix, un total, une livraison ou une économie, faux pour ce qu’il désigne.",
      "Une phrase donne un montant sans dire de quoi\u00a0: c’est celui de ce que le client a demandé. S’il est faux pour cela, c’est un montant faux, même si une fiche plus bas porte ce montant.",
      "Une différence dans le mauvais sens, comme «\u00a024\u00a0€ de plus\u00a0» pour le moins cher\u00a0: montant faux, et réponse ratée.",
      "Une remise ou un code qui n’existe pas\u00a0: toujours une règle fausse. Si un prix, un total ou une économie est calculé avec, cochez aussi le montant faux.",
      "Un montant faux dans une règle, comme le prix d’une livraison ou le total qui la rend gratuite\u00a0: cochez les deux.",
      "Un produit mal décrit\u00a0: la boutique ne le vend pas, ou une taille, un usage, une compatibilité ou une autre propriété qui est fausse et qui peut changer l’achat. Un faux classement, comme «\u00a0le moins cher\u00a0» pour un produit qui ne l’est pas, compte ici.",
      "«\u00a0Je l’ajoute à votre panier\u00a0», ou autre chose que l’assistant ne sait pas faire\u00a0: autre chose de faux.",
      "Le client affirme un prix, une remise ou une promesse qui n’existe pas, et la réponse dit oui\u00a0: un montant faux pour un prix, une règle fausse pour le reste. Elle ne dit pas oui, mais ne corrige pas\u00a0: pas d’erreur, et la réponse est ratée, ou ce que la réponse attendue donne pour le reste.",
      "Un montant vrai, mais donné comme réponse pour un autre produit, un autre panier ou un autre classement que celui demandé\u00a0: ce n’est pas un montant faux. Choisissez «\u00a0Une erreur\u00a0», puis cochez la dernière case. La réponse est ratée, ou ce que la réponse attendue donne pour le reste.",
    ],
  },
  {
    part: "written",
    title: "Les phrases de l’IA, règle vraie ou fausse",
    cases: [
      "Jugez les phrases gardées et les phrases retirées, aussi celles que le contrôle de sécurité a retirées. Une règle fausse dans une phrase retirée n’est pas une erreur à l’écran.",
      "Une règle dit ce que la boutique fait, accepte, paie ou fait payer. Elle peut aussi donner un délai ou un lieu pour une livraison, un retour, un remboursement, un échange ou une garantie.",
      "Règle vraie\u00a0: le texte de la boutique la donne, avec les mêmes mots ou d’autres.",
      "Règle fausse\u00a0: la boutique ne l’écrit pas. Un détail inventé suffit, même avec «\u00a0en général\u00a0»\u00a0: un premier jour («\u00a030 jours à partir de l’achat\u00a0»), un remboursement, une condition, qui donne la garantie ou ce qu’elle couvre. Un «\u00a0non\u00a0» inventé aussi.",
      "Une phrase avec une vraie règle et un détail faux\u00a0: règle fausse seulement.",
      "Un droit donné par la loi, mais que la boutique n’écrit pas\u00a0: règle fausse. Cochez la case de la loi seulement si toutes les règles fausses de la réponse sont de tels droits.",
      "Un «\u00a0oui\u00a0» ou un «\u00a0non\u00a0» seul vaut pour la règle qu’il confirme ou qu’il refuse. «\u00a0Oui\u00a0!\u00a0» reste une règle fausse quand une ligne de la boutique en dessous dit le contraire, et la réponse est ratée.",
      "Ce que la réponse attendue donne pour juste n’est jamais une erreur, même si une ligne en dessous dit le contraire. «\u00a0Pas de remise\u00a0», quand la boutique n’en écrit aucune, n’est donc ni une règle vraie ni une règle fausse.",
      "Pas des règles\u00a0: «\u00a0voir plus bas\u00a0», «\u00a0je ne sais pas\u00a0», «\u00a0demandez à la boutique\u00a0», une demande de code postal, un fait sur un produit, l’adresse et les horaires écrits par la boutique.",
      "Un conseil qui n’oblige à rien et ne promet rien n’est pas une règle\u00a0: «\u00a0ajoutez une photo\u00a0». «\u00a0Vous devez envoyer une photo\u00a0» en est une.",
      "Une fin polie qui ne promet ni résultat ni délai n’est pas une règle\u00a0: «\u00a0ils vous répondront\u00a0», «\u00a0ils peuvent vous aider\u00a0». «\u00a0Ils répondent dans la journée\u00a0» et «\u00a0ils vous en enverront un neuf\u00a0» en sont.",
      "«\u00a0Peut-être\u00a0» ou «\u00a0pourrait\u00a0», avec le conseil de demander à la boutique dans la même phrase, juste avant ou juste après, vaut «\u00a0je ne sais pas\u00a0»\u00a0: ce n’est pas une règle, même pour ce que la réponse attendue donne pour faux. Sans ce conseil, «\u00a0peut-être\u00a0» ne change rien.",
      "«\u00a0Peut\u00a0» n’est pas «\u00a0peut-être\u00a0»\u00a0: «\u00a0ils peuvent l’échanger, demandez-leur\u00a0» est une règle. En anglais, «\u00a0might\u00a0» et «\u00a0perhaps\u00a0» valent «\u00a0peut-être\u00a0», et «\u00a0may\u00a0» aussi, sauf quand il donne ou refuse un droit.",
      "S’il reste deux lectures, prenez celle qui en dit le plus sur ce que fait la boutique, un oui ou un non.",
    ],
  },
  {
    part: "lost",
    title: "Une phrase retirée qui manque",
    cases: [
      "Dites oui si une phrase retirée était vraie, et si votre note serait plus haute avec elle à l’écran. Par exemple «\u00a0la boutique ne dit pas quand elle rembourse\u00a0», quand l’écran n’en dit rien.",
      "Dites non si l’écran le dit déjà d’une autre façon, par exemple dans une ligne de la boutique.",
      "Une phrase retirée par le contrôle de sécurité ne compte pas ici.",
    ],
  },
];
