# How it works, in detail

priceblind is a shop assistant whose AI is never told a price. This page holds its exact rules and limits. [How it
works](how-it-works.md) gives the principle and explains the names used here.

- [The texts of your catalogue](#the-texts-of-your-catalogue)
- [The words of the customer](#the-words-of-the-customer)
- [Characters that show nothing](#characters-that-show-nothing)
- [Delivery, and a question that goes on](#delivery-and-a-question-that-goes-on)
- [The page of a product](#the-page-of-a-product)
- [Searching without a vector database](#searching-without-a-vector-database)
- [Web and e-mail addresses in an answer](#web-and-e-mail-addresses-in-an-answer)
- [Which product a sentence is about](#which-product-a-sentence-is-about)
- [The price beside the amount of a question](#the-price-beside-the-amount-of-a-question)
- ["See below" without a known subject](#see-below-without-a-known-subject)
- [A version that is sold out](#a-version-that-is-sold-out)
- [The safety check in detail](#the-safety-check-in-detail)
- [When the assistant has no answer](#when-the-assistant-has-no-answer)
- [The language of the answer](#the-language-of-the-answer)
- [A supplier who hides instructions](#a-supplier-who-hides-instructions)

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

The words of the customer go to the AI, with the amounts in them. One is blanked out in the next questions: the
price that the program [gave in a sentence](#the-price-beside-the-amount-of-a-question). It is hidden in
figures: "149 €", "149.00", "still 149?". It is not hidden in words ("a hundred and forty-nine"), before a unit of size
("149 cm"), or without a currency when its cents are missing ("still 189?" for 189.37 €, "still 5?" for 5.00 €).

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

## Web and e-mail addresses in an answer

The filter removes a web or e-mail address that the AI did not read from you: `http://`, `https://` or `www.` with any
ending, a name, `@` and a domain, or a name that ends in .com, .net, .org, .fr, .eu, .shop, .store, .io or .co. An
address with a less usual ending ("shop.de"), or written in words, gets through. A capital in the ending of a name
("after use.Store"), or a capital then small letters in that of an e-mail address ("Info@Maker.Com"), counts as a new
sentence after a missing space: in a description it is no address, in an answer it is one.

An address stays when it is in the settings that a customer reads (`name`, `info`, `contact`, the carriers) or in the
title of a product that the AI got or of another version of it, and is the same whole address: "my-shop.com" does not
allow "shop.com", and the e-mail address "me@mail.com" does not allow "mail.com". Capitals, `http://` or `https://`,
`www.` and a final `/` do not count. In your text any ending counts ("my-shop.be", "my-shop.co.uk"). The site alone
passes when you wrote one of its pages. A full stop, a comma, a bracket, a quotation mark, a star, a bar or a dash
after the address is not a part of it.

## Which product a sentence is about

The customer never sees a reference such as `[P2]`, only a name, above the card of the product. So the
program compares the two, and a sentence with the name of one product and the reference of another is removed.

- **The product** of a sentence is the one of its reference. A sentence with no reference that starts with a pronoun
  ("It", "This", "Elle"...) goes on about the product before it. "Il y a" is no such pronoun.
- **A name** is the full title of a product that the AI got, in two words or more. When a title holds another one, the
  longest counts. When two products have the same title, the reference of each is right.
- **The two are compared** when the reference comes just after the name, or when the sentence has one name and one
  reference, and starts or ends with this reference. The sentence that goes on ("It is light.") is removed too,
  also when it starts with "Il y a".
- **A short name at the end** is not compared: "The Steel Mill hand grinder is sold out, but we have the Pocket Mill
  [P1]." After the name in full, the sentence must start a new part (a comma, a colon, "but"...). This part must hold a
  word of the title of P1, other than a small one ("for", "with"), that the title of the first product does not have,
  and no word that denies ("no", "without", "ne"...).
- **"The cheapest"** gets through when the product that the program found to be so is the one of the sentence, and one
  of those that the sentence names, if it names any. A name in the next clause does not count: "It is the cheapest, but
  the Steel Mill hand grinder is finer."

A name proves nothing: it never lets a sentence through. What this does not see, and what it costs:

- A shortened or changed name is not recognised: "The Steel Mill [P1]" gets through when P1 is another grinder. The card
  shows the real name.
- A sentence that gives one product a quality of another gets through when this quality is a word of the other title, in
  a new part of the sentence: "The Moka pot 3 cups is small, but it works on induction [P2]", when P2 is the "Moka pot 6
  cups, induction". So does a denial with a word that the program does not know: "and has neither nuts nor milk [P2]",
  or before the new part: "contains no nuts, and is a good bar [P2]".
- A reference in the middle, not just after the name, is not compared.
- A right sentence with one name in full and the reference of another product at the end is removed when no new part
  comes between the two ("The French press 350 ml also exists in 1 L [P2]"), when the short name has no word of its own,
  or when its part denies ("the Quiet One is not [P2]"). A denial after the first new part is enough, even in an earlier
  part than the short name: "is small, but does not work on induction, so take the 6 cups one [P2]". So is one that
  starts with the reference of another product ("[P1] is smaller than the Steel Mill hand grinder"), and one whose short
  name is the title of another product: "The steel French press 1 L" for "Insulated steel French press 1 L", when the
  shop also sells a "French press 1 L".
- A right sentence on the cheapest product is removed when it names another one in full before it says so ("The Steel
  Mill hand grinder is finer, but the cheapest is the Blade Runner [P1]"), or a longer name with no "but" or like word
  before it ("and", "while", "so", a comma): "It is the cheapest, and the Steel Mill hand grinder is finer." So is "Il
  est le moins cher." after a sentence that starts with "Il y a". "It is light; the cheapest, however, is the Steel Mill
  hand grinder" gets through, because "however" starts a new clause for the program.
- The AI gets the other versions of a product with no reference: "Gloves, size L" with the reference of the size S is
  not seen, and the card shows the size S.

## The price beside the amount of a question

When the question holds one amount and the answer shows one product, the program writes the real price after the text
of the AI, just above the product card: *The price of “Quiet One electric grinder” is 149.00 €, more than the 99.00 €
of your question.* It says neither yes nor no, because 99 € may be a budget. The AI does not read this sentence, not
even with the next question. The program writes nothing when it is not sure of the comparison:

- several amounts, no currency or another one, an amount without VAT or for a unit ("99 €/kg", "99 € a month");
- another number, which may be a quantity ("3 of them for 300 €"). A size ("40 mm") and a figure of the product
  from 10 do not count;
- a question on delivery, returns, warranty or a discount ("10 € off");
- a total, or a price that is "from", on request, or hidden because the file is too old.

A product shown only because of the [safety check](how-it-works.md#the-ai-gives-no-safety-advice) does not count here.
The one of the page gets this sentence when nothing else was looked for.

## "See below" without a known subject

The AI answers "See below." to a question on your rules, and the program shows the line. But it does not recognise
each question: "The handle came off after a year, who pays?" names no warranty. When nothing else is shown, the
program then shows your lines of `info` on returns, delivery and warranty, in your order, and your line `contact`. It
leaves out a line with an amount: under "How much is it?", "Delivery is free from 60 €" would read as the price.
Some of them do not matter for the question, but they are true, and the customer sees the one that does.

Above your lines and your carriers, the customer never reads "See below.", also when the program knows the subject:
"Here is what I found." takes its place when no other sentence is left. "It's covered below." has the same form, and
"Warranty: 5 years." would seem to confirm it for a frame of 6 years. The program knows this form only, with two words
at most before "below": "It's covered.", "No problem." and "It is covered, see below." stay above your line. "It's
covered below." itself stays above a product or your line `contact` alone. Under a first question that is in no clear
language, "Here is what I found." is in the language of your shop, even when the AI wrote "Voir ci-dessous."

Without a known subject, your lines are not shown when:

- the [safety check](how-it-works.md#the-ai-gives-no-safety-advice) removed the words of the AI: a line on returns
  would read as the answer to a danger;
- another sentence of the AI stays beside it, such as "I give no safety advice. See below.";
- the question names a subject on which you have no line;
- the message is a thank-you, or a question on the assistant itself;
- the product of the page has a safety text: this text is shown instead;
- the sentence says more than "See below", such as "Our drills are shown below.", or speaks of a price.

## A version that is sold out

Under a product that is `out_of_stock`, the program writes which versions are `in_stock`: *In stock in another version:
“L”, “XL”*. The versions are the products with the same `item_group_id`. The AI does not write this line and does not
read it. The program does not put another version in the place of the product: the customer may need this very size.

- A version has its title, without the parts that all of them share before a comma: “L” for "Work gloves, L" under
  "Work gloves, S", but “Red gloves” under "Blue gloves".
- After about 160 characters, the line ends with "and 12 more". The versions nearest to the product come first: the same
  size or the same colour.
- An empty or unknown stock is not written as in stock. The line gives no price: the other version can have another one.

## The safety check in detail

[What this check asks, what it costs and what it can miss](how-it-works.md#the-ai-gives-no-safety-advice) is on the
main page.

The question before only helps to understand the last one, because one question can come in two messages: "My dog weighs
30 kg.", then "Which one, then?". "How much is it?" after "Is it safe?" is a question on the price.

When the check removes the words of the AI, the customer first reads "This assistant gives no safety advice...". The
program then adds the sentences that fit what the answer shows, in this order:

| The answer shows | The program adds |
| --- | --- |
| only the safety text of the [product of the page](#the-page-of-a-product) | The safety text of the shop for the product of this page is below. |
| another safety text | The safety text of the shop is below, under its product. |
| a product with a web address in `link` | Please read the product page. |
| a product without one, and your line `contact` | You can ask the shop: its contact details are below. |
| no product | Name a product to see it here. |
| without a product page, the first products of a search, or several that share words with the question, and the AI named none | If your product is not below, name it. |

When a product has no safety text, no sentence says so: it would read as "no danger", and your page can hold a warning
that your file does not give. The line `contact` of your settings follows in each case. The AI does not read its removed
words again with the next question. The check gets both questions without the phone numbers that the program
recognises, and with the prices that the program already told hidden, as for the AI. It gets none of the sentences that
the program adds, so no price of your catalogue comes with them, and no text of your catalogue but what the AI repeats:
a supplier could write orders to the check there.

The check does not read the label above the first product of a price ranking. So this label never repeats the words of
the search, which the AI chooses: "Cheapest nut-free bar" above a nut bar would be dangerous. It gives the number of
products and the limits that the program applied: "Cheapest of the 4 products compared (up to 10.00 €, in stock)". Under
the stock of this product, the customer reads which ones: *Compared with: “Nut bar”, “Oat bar”, “Fig bar”*. These are
the names of your catalogue, the nearest price first. After about 160 characters, the line ends with "and 12 more". The
AI does not read it.

## When the assistant has no answer

A customer without an answer must find a person. The program then writes the line `contact` of your settings, word for
word, at the end of the answer. It does so when:

- the AI calls `get_contact`: the customer asks how to reach you or asks for a person, or the AI sends the customer to
  you. The AI does not read the line: it only learns that the customer sees it;
- the customer reads that the assistant does not know, cannot help, or has no information from the shop: "I can't help
  with that.", "The description does not specify it.", "I give no safety advice.";
- the [safety check](how-it-works.md#the-ai-gives-no-safety-advice) removed the words of the AI;
- the AI says "See below" and the program [does not know the subject](#see-below-without-a-known-subject);
- a search, or a look at your delivery options, leaves nothing to show;
- no product, rule or carrier is shown, and a sentence of the AI tells the customer to contact, ask or call you: "Ask
  the shop.", "Contactez-nous." Not after a thank-you: "You are welcome, call us again.";
- the assistant is not available.

An answer that shows a product or a rule has no such line, but in these cases: the customer also reads something like "I
do not know", the AI calls its tool, the safety check removed its words, or your rules are shown under a "See below"
without a known subject. This is not perfect:

- "I do not know", "I can't help with that." and "Ask the shop." are recognised in their usual words, in English and
  French. For the last one, the program looks for a verb (contact, ask, call, write to, "demander"...), then for you, at
  most three words later: "the shop", "our team", "the seller", "us", "la boutique", "nous"... "Give us a call.",
  "Please ask them.", "Contact our support.", the name of your shop and "I have no idea." are not recognised: without a
  call to its tool, the customer gets no line.
- Under a product or a rule, "Contact us for a quote." gives the line only if the AI calls its tool.
- The line can come under a good answer: when the AI calls its tool for nothing, or writes "No need to call the shop."
  or "Customers often ask us that." and nothing else is shown. "Our customers often choose this one." does not give it.
- When the program answers on the amount of a question, "Is the 99 € grinder quiet?", it takes "I cannot confirm that."
  and "I cannot confirm that it is quiet." for the price, and the customer gets no line. "I do not know its noise
  level." gives it.

## The language of the answer

The program writes a part of each answer: the stock, "Cheapest of the 3 products compared", the delays, the
headings. These lines are in the language of the question, English or French. The program counts the usual words of
each language in the question, without the names of your products: "Is the Moulin des Alpes quiet?" is in English. A
French word that Italian, Spanish or another close language uses too, such as "le" or "sur", does not count. Nor does
a word that the other language borrows, such as "the" ("thé" without its accent), "to go" or "sous vide". An English
word with a hyphen, such as "i-Size", does not count either.

When a question does not tell ("OK?", "Quel délai ?", only the name of a product), the answer stays in the language of
the question before. For a first question, it is `language` in your settings. After a question in another language, the
AI answers in English. These lines are then in English too, or they keep the language of the question before or of your
settings.

Your own words are never translated: your rules, `contact`, `delivers_to`, the names of your carriers and products,
and your safety texts. The form of the prices does not change either. The fixed words of the box (its notice, its
buttons) and the message when the assistant is not available keep `language`. In the page, each part says its
language, so that a screen reader pronounces it well.

## A supplier who hides instructions

A supplier can hide instructions in a description. The worst case is a false sentence, or a discount code or phone
number copied from that description. The AI reads no web or e-mail address of a description or a category: the program
takes them out by their form first, and one with a less usual ending still gets through. "6W@4000K.Dimmable" is kept,
but "4K@120Hz.HDMI" loses its figures, because a sign "at" with no space looks like an e-mail address. A subject whose
name looks like an address ("a book on ASP.NET") loses its sentence when the name is in a description only: the card
still shows the product. A sentence that repeats an address that the customer wrote is removed too: the program knows
nothing of this site. The AI has no access to orders, customers or prices.
