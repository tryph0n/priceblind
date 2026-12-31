# From your own back end

For a site with its own Python back end, skip the server and call the assistant directly.

First follow [the guide](setup.md) from the top to the end of part 2: it gives you `shop.toml`, the catalogue and the
model. Install the program in the Python environment of your site, and run the example in the folder of `shop.toml`.

This example prints all that the customer must read, in the order of the chat box:

```python
import logging

from priceblind.assistant import Conversation
from priceblind.shop import Shop

shop = Shop("shop.toml")


def lines_to_show(conversation, question):
    try:
        answer = conversation.ask(question)
    except Exception as error:  # no answer from the model, or not in time
        logging.error("No answer from the model: %s", type(error).__name__)
        return [shop.labels["error"], shop.contact]
    lines = [answer["text"]]  # advice, checked, sometimes with the real price at the end
    for product in answer["products"]:  # it also has: id, image
        lines += [product["note"], product["title"], product["price"]]  # note: "Cheapest of the 2 products compared"
        lines += [product["availability"], product["versions_in_stock"], product["compared_with"]]
        lines.append(product["link"])  # the text can say "Please read the product page."
        for safety in product["safety_texts"]:
            lines += [safety["kind"], safety["text"]]
    lines.append(answer["total"])  # of the products that the customer wants together
    if answer["delivery"]:  # when the customer asks about delivery
        lines.append(answer["headings"]["delivery"])  # the heading: it says where you deliver
        lines += [f"{option['carrier']}: {option['cost']}, {option['days']}" for option in answer["delivery"]]
    lines += answer["info"]  # your lines of `info` on this subject
    lines.append(answer["contact"])  # your line `contact`, when the customer needs it
    return [line for line in lines if line]  # what does not apply is an empty text


conversation = Conversation(shop)  # one per visitor
for line in lines_to_show(conversation, "Which grinder for espresso?"):
    print(line)
```

**Show every part of the answer.** The AI states no delivery cost, no total and no rule of your shop: a customer who
reads only `text` misses them.

**The lines of the program are in the language of the question**, English or French, and `answer["language"]` gives it:
"en" or "fr". Your own words stay as you wrote them. Take the headings from `answer["headings"]`: `shop.labels` keeps
the language of the shop. For a screen reader, give the two languages in the
[`lang` attribute](https://www.w3.org/TR/WCAG22/#language-of-parts) of each part. In `delivery`, `name` is the name of a
carrier alone, and `carrier` adds the postcodes in the words of the program.

**`ask` raises an error when the model does not answer:** a `TimeoutError` after the `timeout` of `[model]`, or another
one when the provider refuses or sends a broken answer. Catch them all, as above: the customer then reads a sentence and
how to reach you. Log the type of the error and not its text, which can hold words of the provider. The failed question
is forgotten, and the next one works.

Your page can receive the whole answer: it holds only what a customer may read. The sentences that the program
removed are not in it, because they can hold a false price. For your own logs, read them in `conversation.checked`
after `ask`: each sentence of the AI for the last question, with the reason when it was removed, or `None`. Above a
rule or a carrier, a "See below." has `None` too, but the page does not show it: it shows "Here is what I found."
when no other sentence is left. Never send `conversation.checked`, `conversation.messages` or
`conversation.safety_check` to a page: they can hold a false price or unsafe advice. Ask one question at a time in a
conversation: two at once mix their messages.

The limits (questions per day, length, number of conversations) and the hour after which a conversation is
forgotten belong to `serve`: here, they are yours to add. So are the sentences that say it is an AI and ask for no
sensitive data: show `shop.labels["notice"]` before the first question.

On the page of a product, give its `id` or its `item_group_id` too:
`conversation.ask("Is this one quiet?", product="42")`.

The `id` of a product in the answer is the one of your catalogue. If you already have a product card in your templates,
use the `id` and draw your own card: the price then comes straight from your shop, with no delay at all.
`answer["text"]` can also hold the price of the product, from the catalogue file: when this file is late, the two
differ.

`note` and `compared_with` go together: *Cheapest of the 3 products compared*, then *Compared with: “Corded drill”,
“Cordless drill 18V”*. Both are empty for a product that is not the first of a price ranking. If you draw your own card,
show the two: without the names, the customer cannot tell what was compared. Your page still works without
`compared_with`. Write it as text, not as HTML: it holds the names of your catalogue.

Keep the `safety_texts` of each product whole and next to it, and write them as text, not as HTML. `kind` is the
heading, or "".
