# How it works, in detail

priceblind is a shop assistant whose AI is never told a price. This page holds its exact rules and limits. [How it
works](how-it-works.md) gives the principle and explains the names used here.

- [The texts of your catalogue](#the-texts-of-your-catalogue)
- [The words of the customer](#the-words-of-the-customer)
- [Characters that show nothing](#characters-that-show-nothing)
- [Delivery, and a question that goes on](#delivery-and-a-question-that-goes-on)
- [The page of a product](#the-page-of-a-product)
- [Searching without a vector database](#searching-without-a-vector-database)

## The texts of your catalogue

Amounts written in a description are blanked out ("Was 99 €" becomes "Was [price hidden]"), and removed from a name. A
currency hides the numbers on both its sides, because "Pack of 5 € 149" does not tell which one is the price: the AI
does not read the 5 either. After an amount such as "149 €", a number with its unit stays ("149 € 18V").

The text inside `<style>` and `<script>` tags and the codes of WordPress page builders are not words: they are
removed, and the text between two codes stays. The program knows a code by an underscore in its name (`[vc_row]`), a
value between quotes (`[col span="6"]`) or the `/` of its end (`[/col]`). Any other text in brackets stays: "[2
pieces]", but also a code such as `[row]`. Web and e-mail addresses are removed too, from a description, a category,
and the brand, colour, size, material and `mpn` that join the description (a brand "Booking.com" reaches the AI as
"Brand: ."). A name keeps its addresses, also those of a colour, a size or a material that joins it.

## The words of the customer

The words of the customer go to the AI, with the amounts in them. One is blanked out in the next questions: the price
that the program [gave in a sentence](how-it-works.md#the-program-reads-the-answer-before-the-customer-does). It is
hidden in figures: "149 €", "149.00", "still 149?". It is not hidden in words ("a hundred and forty-nine"), before a
unit of size ("149 cm"), or without a currency when its cents are missing ("still 189?" for 189.37 €, "still 5?" for
5.00 €).

So the AI does not get a budget equal to that price ("a grinder for 149 €?"), and cannot search with it. Any other
amount works. A price that the customer read only on a product card goes to the AI if a question repeats it.

## Characters that show nothing

The AI gets no character that shows nothing on the screen, such as a space of no width or a soft hyphen: a text that a
person cannot see could give it instructions that you would never find in your catalogue. The program removes them from
your texts, from the names, the descriptions and the categories, from the question and from the earlier answers. The
search reads the same text. The customer still reads the names and your lines as you wrote them.

## Delivery, and a question that goes on

The customer needs no postcode: for a question about delivery, the program shows every carrier with the postcodes it
serves, even if the AI forgets its tool. It recognises the usual words of such a question, not all of them.
The program does not read the customer's town, postcode or country: the list is always whole, and its heading says
where the shop delivers (`delivers_to`), or to ask the shop first for a delivery abroad. Under a question only on a
return or a warranty, it shows no carrier, so that no delivery time reads as the time to return a product.

Under a question on something else, the carriers and your lines on delivery come only when a sentence of the AI names a
delivery with a time, a place or a person: "We deliver it in 10 days." The program removes "It is in stock and can be
shipped." and "The lead time is 15 days." too, but shows no carrier for them: its days would read as the time to make
the product. The price is that some answers on delivery lose the carriers, when the AI does not call its delivery tool:

- a period only, under "Can I have it by Friday?";
- a speed without a time that the program knows: "It ships fast.", "Shipping is quick.", "Il est livrable rapidement."

The sentence is removed all the same. If the answer shows a product, the customer then reads nothing on delivery, and
not your line `contact` either.

A question that names no subject ("And to Corsica?") goes on with the one before it: delivery, returns, warranty or
discounts. The program shows the carriers or your lines again, and removes what the AI says, unless it copies you, says
that it does not know, asks a question, names a product with its reference, or only sends the customer to you or to what
is below. "Please ask the shop." and "I do not know." stay, but "I do not know if we deliver there." does not when your
shop has a line or a carrier on it. This ends when the customer names a product, or when the AI finds one. A
thank-you without a question or a figure, or "Are you a robot?", is answered as usual. When the AI calls its delivery
tool and finds no product, the program takes any question for one on delivery, also a first question or a thank-you. The
price is high: after a question on delivery, most right answers on another subject are lost, and nearly all of them when
the AI calls its delivery tool. "Can I pay by card?" shows the carriers, and so does "Is it heavy?" if the AI does not
look the product up again. The program does not know these subjects, and a lost answer is better than a false "yes" on
delivery.

## The page of a product

A customer who reads a product page asks "Is this one quiet?". When your page [gives the id of its
product](setup.md#the-two-lines-of-your-page), the program looks this product up and gives it to the AI with the
question, as `get_product` does: the description, the stock and the other versions, and no price.

- **It is shown when the AI names it**, with its card, its price and its safety text. On the same page, "Do you
  deliver?" gets the carriers and no card, and the price of this product does not count in the budget of a search.
- **Its safety text does not need the AI to name it.** To "Is this one dangerous?", the AI writes "No, not at all." or
  "It is 100% safe.": the program removes these words. When no word of the AI is left, the card of this product comes
  with the safety text of the shop, and a sentence says that it is the text of the product of this page. The program
  does not know what the question is about, so the text also comes when all the words on a colour or a price were
  removed.
- **This text does not come** when the AI names a product (the card of that product is shown), when a search found other
  products, under a thank-you, nor on delivery, returns, warranty or discounts. After a question on delivery, the
  customer then reads only the carriers.
- **A product that the customer names comes first**: its card is shown, and not the one of the page.
- **After the [safety check](how-it-works.md#the-ai-gives-no-safety-advice), this product always comes.** When this
  check removed the words, the card of the product comes in each of these cases, also without a safety text: the
  customer needs its link. It comes after a product that the customer names, because the program can be wrong on the
  name: "this car seat" shares two words with "Red car seat".
- **The customer can change page.** The AI learns with each question which page it was asked on. The description and
  the other versions come once in a conversation, then only the name and the stock. They come again when your catalogue
  gives a new description, or a new stock of one of them.
- **With an `item_group_id`, the page does not say which version the customer looks at.** The program takes the first
  one in stock, or the first one when none is. The AI gets the stock of the others too, and is told to say which one it
  speaks of.
- The id can be anything, because a visitor can change it. It only chooses a product of your catalogue, which is public.
  The AI never gets the id itself.

To name the product of the page does not end the subject before it: the customer had it before his eyes all along. So
after a question on delivery, the carriers come back under each answer until the customer names a product or the AI
finds one, and a right "Yes." to "Is this one quiet?" is lost. A false "We cover Corsica as well for this drill." can
pass, as without a page, but the carriers are shown with it.

## Searching without a vector database

The search is the full-text engine built into SQLite. On a public dataset of 43,000 real products (without
prices) and 480 real queries, it does as well as a small embedding model, in about 30 milliseconds and without
another service to run. Combining both would do a little better:
[figures](measurements.md#is-plain-search-good-enough).

Four problems mattered more than the engine:

- **"The cheapest grinder" is not a pack of grinder cleaning tablets.** When sorting by price, the program
  first keeps the category of the best match. The label gives no category, because only a part of it may have been
  compared: "Cheapest of the 4 products compared (in stock)". When a word of the search is not in the name or the
  category of the first product, there is no label: [one mistake of this
  kind](measurements.md#mistakes-that-reached-the-customer-in-the-blind-version) was recorded before this rule.
- **A small model picks a wrong category or searches in the wrong language.** If a filter leaves nothing, the
  program widens the search instead of answering "we do not have that".
  When the shop has the category that was asked, the search keeps this category and those under it ("Gloves >
  Winter"), not another one that holds the same word ("Children's gloves"). Capitals and spaces around ">" change
  nothing. If this category holds no match, the nearest products are shown and none is called the cheapest. When no
  category has the name that was asked, the program looks for it inside the names: "Winter" finds "Gloves > Winter".
- **No search can leave a product out.** "Chocolate without nuts" also finds a chocolate with nuts. When the question
  or the search of the AI holds "without", "free", "zero", "no", "not", "sans", "zéro" or "non", the program does not
  tell the AI that the products match: it says that this word left none out, and to rely on the name and the description
  of each one. "I have no idea which one to take" gets this note too, which is true there as well. "Is delivery free?"
  does not, but "Do you deliver nut free bars?" does. "Syrup without sugar" is still found by its name. The program
  knows these words only: after "I can’t eat nuts, a chocolate?", it still says that the products match.
- **When the customer names a product, the program looks it up itself** and gives it to the AI with the
  question. The answer is faster, and a small model cannot forget to search.
