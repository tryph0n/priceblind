# Set it up on your shop

This guide is for the person who looks after your site, with a terminal and a small server. The merchant's part is
to write the texts of `info` and `contact`, and to compare a dozen prices.

Three steps, then a way to measure: give it your catalogue, give it a model, put it on your page.

## What you need

A try on your computer needs much less than an open shop. Start with the try.

**To try it freely on your computer:**

- Git, and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv downloads the rest: Python, and the
  libraries of the small web server.
- A catalogue file: a product feed, an export with our SQL file for PrestaShop or WooCommerce, or a
  spreadsheet.
- A model, and its key if it needs one. The command `check` needs no model.

**To open it to customers:**

- First read [when a model can open](going-live.md).
- A server that is always on. This guide is for Debian and Ubuntu.
- An address with HTTPS.
- A way to add two lines, or a module, to the page of your shop.
- For the hourly SQL task: an access to the database.

[Step 3](#3-put-it-on-your-page) says what to check on the server.

## Try it

```bash
git clone https://github.com/tryph0n/priceblind
cd priceblind
cp priceblind/demo/shop.toml shop.toml
```

This copy holds the settings of the demo shop. Go through all of it before you show it to anyone:

- `name`, `catalog`, `price_example`, `delivers_to`, `info`: yours.
- `contact`: off in the demo. Turn it on, with your own phone, address or link.
- `language`: `"en"` or `"fr"`, the language of your shop. The program writes the words of the box in it. In an
  answer, [its lines follow the question](how-it-works-details.md#the-language-of-the-answer).
- `[[delivery]]`: customers see these costs as they are. Replace the three blocks of the demo, or delete them.
- `max_age_hours`: off in the demo. [Turn it on](#keep-it-fresh).

The others can wait: [all the settings](#all-the-settings) are in one table at the end of this guide.

Put your catalogue next to `shop.toml`, under the name written after `catalog` (part 1 says how to get one).
Then:

```bash
uv run priceblind check shop.toml
```

Without uv, you need Python 3.11 or later: type `pip install .` in a virtual environment, then the same
commands without `uv run`.

## 1. Give it your catalogue

The program reads one file. You give it in one of three ways: a product feed, an export with an SQL file, or a
spreadsheet.

The program never connects to your database, and it has no code to do so. With the SQL file, a task outside the
program reads the database: `cron` runs `mysql` each hour, with an access to the database (see [Keep it
fresh](#keep-it-fresh)).

### You already have a product feed

If you advertise on Google Shopping, Meta or a price comparison site, you already export a feed (XML, CSV or
tab-separated). Point `catalog` at that file. This is the best option when the feed comes from your shop
software, because the shop has already applied its own taxes and promotions.

`catalog` takes a file, not a web address. If your feed has an address, download it next to `shop.toml`:

```bash
curl -fsSR -o feed.xml.new "https://www.your-shop.com/feed.xml" && mv feed.xml.new feed.xml
```

If the site answers with an error, the last good file stays in place.

Feed modules make mistakes too. On a PrestaShop test shop, a third-party module gave 2 wrong prices out of 15
for products with variants. That is what `check` is for. If you send this feed to Google, Merchant Center also
compares its prices with your product pages, for free, and [lists the wrong ones that it
found](https://support.google.com/merchants/answer/12159029).

### PrestaShop or WooCommerce without a feed

Your hosting company or IT person runs one read-only SQL file with the ordinary MySQL client. The password of the
database does not go in the command, where [other accounts of the machine can read
it](https://dev.mysql.com/doc/refman/8.4/en/password-security-user.html). Write it in the file `.my.cnf` of your home
folder:

```ini
[client]
host = localhost
user = your_user
password = "your_password"
```

Then, in the folder of `shop.toml`:

```bash
chmod 600 ~/.my.cnf                             # only your account can read it
cp priceblind/recipes/prestashop.sql .
```

- For WooCommerce, take `woocommerce.sql`, in the same folder, here and in the rest of this guide.
- If your tables do not start with `ps_` (or `wp_` for WooCommerce), make your copy with your own prefix, in place of
  the line `cp`: `sed 's/ps_/abc_/g' priceblind/recipes/prestashop.sql > prestashop.sql` (`s/wp_/abc_/g` for
  WooCommerce).
- Then edit the few settings at the top of your copy (site address, country, language).
- In `shop.toml`, write `catalog = "catalog.tsv"`.

Run the export. To run it again, type only this command:

```bash
mysql --batch --default-character-set=utf8mb4 YOUR_DATABASE < prestashop.sql > catalog.tsv.new \
  && mv catalog.tsv.new catalog.tsv
```

- The file reads products, prices, taxes and stock status. No customer, no order, no purchase price.
- It exports no safety text. The program reads them in a column that you add: [Warnings and safety
  information](#warnings-and-safety-information).
- It exports one category per product, with its last name only (no path). When products are filed in "Bikes" itself, a search in it
  leaves out those of "Electric bikes". To give the path, change the `product_type` line of
  your copy: the files do not do it, because it was not tried on a real shop.
- It exports the barcode of each product (`gtin`), and not those of its sizes and colours. WooCommerce has this field
  since version 9.2: with an older one, the column is empty. This column was not tried on a real shop: compare a few
  barcodes with your products.
- It exports the prices of the moment. If a sale ends at noon, the old price goes on until the next export:
  run it every hour rather than every night.

Both files give the same prices as the shop's own engine on the test shops: [how that was
checked](../tests/real_shops/README.md). Modules that change prices are not covered. A product whose sizes or
colours have different prices is shown once, as "From 12.00 €". To show the price of each size, use a feed
with one line per variant.

Three cases are [not covered by these tests](../tests/real_shops/README.md#not-covered). Compare them with your site:

- **PrestaShop, the start and the end of a sale.** The export reads the clock of the database. If it is not on the time
  of your shop, the price is wrong when a sale starts and when it ends, for the difference between the two clocks: one
  or two hours for a shop in France on a server in UTC. The check is below.
- **PrestaShop, a pack** with a part that is sold out: look at its stock status.
- **WooCommerce, a visitor of another country than your shop:** a price can differ by one cent.

To check the clock, run this line on the database:

```bash
mysql --execute "SELECT NOW();"
```

It must give the time of your shop. PrestaShop shows its time zone under International, Localization. For a shop in the
United Kingdom, Ireland or Portugal, do it in summer: in winter, many servers have the right time by chance. If the time
is another one, add this line above `SET @now` in your copy, with your time zone:

```sql
SET time_zone = 'Europe/Paris';
```

It changes the clock of this export only. If the database answers `Unknown or incorrect time zone`, ask your hosting
company to [load the time zones](https://dev.mysql.com/doc/refman/8.4/en/time-zone-support.html#time-zone-installation).

### Anything else

Make a CSV with one line per product. A spreadsheet is enough, and French or Windows formats are fine (`;`,
accents, the "Unicode text" of Excel). The first line holds the names of the columns. The file must end with a
line break, otherwise it is refused, because the export may have been cut. If yours is complete, add one:
`echo >> catalog.csv`. For a home-made shop, ask your developer for one `SELECT` that returns these columns.

| Column | Needed | Example |
| --- | --- | --- |
| `id` | yes | `4021` |
| `title` | yes | `Steel Mill hand grinder` |
| `description` | strongly advised | what a good salesperson would say about it |
| `product_type` | advised | `Grinders`. For a tree, write the whole path with `>` between the levels, as [Google asks](https://support.google.com/merchants/answer/6324406): `Grinders > Manual`. A search in `Grinders` then takes `Grinders > Manual` too. With only the last name (`Manual`), the shop cannot say what is under what: a search in `Grinders` finds only the products filed in `Grinders` itself |
| `price` | no | `89.00`, final price, tax included, one currency for the whole file. `1 299,00`, `1.299,00` and `€1,299.00` are read too; `1,299` alone is unclear, so the line is left out. Empty or zero means "price on request" |
| `sale_price`, `sale_price_effective_date` | no | `79.00`, `2026-12-26T00:00+0100/2027-01-31T23:59+0100`. Without `+0100`, the time is read as UTC, [as Google does](https://support.google.com/merchants/answer/6324460). A sale price must be below the `price`, [as Google asks](https://support.google.com/merchants/answer/6324471): a sale price above it is ignored, and one with no `price` shows "price on request". `check` and `serve` count them |
| `availability` | advised | `in_stock`, `out_of_stock`, `preorder`, `backorder`. Empty counts as in stock, any other word does not |
| `link`, `image_link` | advised | web addresses |
| `item_group_id` | for variants | the same value for all sizes and colours of one product. Under one that is sold out, the customer reads [which others are in stock](how-it-works-details.md#a-version-that-is-sold-out) |
| `gtin` | no | `4006381333931`. The barcode (EAN, UPC, ISBN-13): 8, 12, 13 or 14 digits with a right check digit ([GS1 General Specifications](https://www.gs1.org/standards/barcodes-epcrfid-id-keys/gs1-general-specifications), sections 2.1 and 7.9). A customer who types it, with spaces, hyphens or zeros at the front, gets this product, and the number reaches the model. An ISBN of 10 characters is not read. An empty `gtin` is ignored. One that is not a number or has no right check digit is ignored too, with a warning in the log. Each version can have its own; two products with the same one are both found |
| `price_is_from` | no | `yes` if `price` is the lowest of several |
| `consumer_notice` | for a product with a warning | `safety_warning:"Flammable. Keep away from heat."`, or the text alone. Several columns can have this name: see [Warnings and safety information](#warnings-and-safety-information) |
| `brand`, `mpn`, `color`, `size`, `material` | no | they can be searched |

These are [Google's names](https://support.google.com/merchants/answer/7052112), except `price_is_from`. Any
other column is ignored: your purchase price can stay in the file, the program does not load it.

A text with the separator or a line break needs quotes around it, and a quote inside it is written twice, as a
spreadsheet does ([RFC 4180](https://www.rfc-editor.org/rfc/rfc4180#section-2)). When a closing quote is missing, the
text can go on into the next products, with their purchase prices. The whole file is then refused, with the number of
the line. The program recognises the next product by a price with decimals or a currency, a stock status such as
`in_stock`, or an address that starts with `https://`, with no space before them. When the last product that is joined
has none of these, there is no error. So write `89.00` or `89 EUR` rather than `89`, and fill `availability` and `link`.
A right text that ends with a table of prices or of numbers with decimals, with no space after the separators, can be
refused too: add a line break at the end of this text.

**The usual traps of a home-made export.** [`check`](#then-compare-with-your-site) finds some of them only:

| Trap | Does `check` find it? | What to do |
| --- | --- | --- |
| Prices without tax | no: you see it when you compare the prices that it prints | export the price that the customer pays |
| The price of an old sale | no, when it is below the normal price. `check` prints up to three products on sale: compare them | empty `sale_price` after the sale, or give its dates |
| Prices in cents, `8900` for `89.00` | no: it prints 8,900.00 | divide by 100 in the export |
| HTML in a text | there is nothing to find: the program removes the tags. But a comma in them, in a text without quotes, leaves the product out, and `check` names it | put the text between quotes |
| One line for each size | yes, when the sizes have the same `id`: only the first one is kept, and the whole file is refused when this is more than one line in ten. No, when `item_group_id` is missing: the sizes are read as different products | a different `id` on each line, and the same `item_group_id` |
| Two columns with the same name | yes: the file is refused when the program reads this column | keep the right one. Only `consumer_notice` can be there several times |
| A text that is not in UTF-8 | in part: the usual Windows files are read well, and some others are refused. It does not see letters that were damaged before, such as "ThÃ©iÃ¨re" | look at the names in the list of prices, and export in UTF-8 |
| A file that is cut | yes, in the middle of a line. No, just after the end of a line | compare the number of products, at the top of what `check` prints. `serve` [writes in its log](#what-the-log-says) when a new file has fewer products |

### Warnings and safety information

Write in `consumer_notice` what your product page or the label says about a danger. The customer reads it word for
word under the product, in each answer that shows this product, whatever the AI says. The AI does not read it: it only
learns that the website shows it. Without a text, the customer reads nothing about it, and never "no danger".

In the European Union, an online offer must show "any warning or safety information to be affixed to the product or to
the packaging or included in an accompanying document" ([Regulation (EU) 2023/988, article
19](http://publications.europa.eu/resource/celex/32023R0988#art_19)). The chat box does not replace your product page:
write the text on both.

The program reads the [forms of Google](https://support.google.com/merchants/answer/17224374), and a text alone:

| You write | The customer reads |
| --- | --- |
| `Flammable. Keep away from heat.` | the text |
| `safety_warning:"Flammable. Keep away from heat."` | "Safety warning", then the text |
| `prop_65:"..."`, `legal_disclaimer:"..."` | "California Proposition 65 warning" or "Legal disclaimer", then the text |
| another type, `choking_hazard:"Small parts."` | your word as the heading, "choking hazard", then the text |
| a type and no text, `safety_warning:` | nothing: `check` and `serve` warn you |
| a quote is missing, `safety_warning:"Flammable.` | nothing: in XML, a MySQL export or a cell of a spreadsheet, the product is left out, and `check` names it. Written like this in a CSV file, the whole file is refused. Half a warning can say the opposite of the whole one |

- **Several texts:** one column for each, all with the name `consumer_notice`. In XML, one element for each:

  ```xml
  <g:consumer_notice>
    <g:notice_type>safety_warning</g:notice_type>
    <g:notice_message>Flammable. Keep away from heat.</g:notice_message>
  </g:consumer_notice>
  ```

- **A comma or a line break in the text:** make the CSV file with a spreadsheet, or with the CSV library of your
  developer, and not by hand: they write the quotes that the file needs. Without them, the customer can read half of a
  warning, and `check` does not always see it. After the first export, read one of these texts in the assistant.
- **HTML:** bold, italics and other tags of style are removed, a line break stays, and a link becomes its words and
  its address, which nobody can click. Any other tag is shown as you wrote it.
- **Length:** the program never shortens a text. Google takes 1,000 characters. Up to 200 characters for one product,
  the chat box shows the text at once. A longer one is always folded, so that the prices stay on the screen of a
  phone. One line stays visible and names what is folded: "Safety warning: read the text". A click opens the text, and
  the line becomes "Safety warning: hide the text". The regulation above asks that the offer shows a warning "clearly
  and visibly", and does not say if a click is allowed: one more reason to write the text on your product page.

The two SQL files for PrestaShop and WooCommerce do not export these texts, because each shop keeps them in its own
place. Ask your IT person to add a column with the name `consumer_notice`.

### Write the texts of your shop

In `info`, write your rules, with the usual words of your customers. On delivery, returns, warranty and discounts, the
AI does not state them: the program shows your line, word for word, under the answer. So each line must make sense
alone:

```toml
info = """
Delivery is free from 60 €.
Returns: 30 days, unopened products only.
Warranty: 2 years on every machine.
"""
```

- **One rule on one line.** In "Returns: 30 days. Delivery is free from 60 €.", the program sees a line on returns, and
  does not show it for a question on delivery.
- **The whole rule on this line, with the name of its subject.** With "Returns:" alone and the rule on the next line,
  the customer reads only "Returns:". With "Unopened products only, within 30 days.", without the word "returns", the
  customer reads that there is no information from the shop.
- **A capital letter, a figure or a dash at the start.** The program joins a line that starts with a small letter or a
  parenthesis to the line above it.

`check` prints each rule after the word `info:`, as your customers will read it.

The program removes a sentence of the AI that gives a rule in other words. It knows the usual wordings only: "Students
get a reduction." gets through. On any other subject, such as opening hours or payment, the AI answers from your text
and your line is usually not shown: a false sentence without a figure ("We open on Sunday.") gets through. An amount
that the AI writes itself is removed on every subject.

In `contact`, write in one line how to reach you: a phone, an address, your hours, a link.

```toml
contact = "Call 04 65 71 00 12, Tuesday to Saturday, 10:00 to 19:00."
```

The program shows this line word for word, at the end of the answer, when a customer asks how to reach you, when the
assistant has no answer or sends the customer to you, and when it is not available. The AI does not read it. [When
it is shown, and what gets through](how-it-works-details.md#when-the-assistant-has-no-answer).

- It is plain text: a customer cannot click a link in it, so keep the link short.
- Write your phone and your e-mail here, not in `info`. The same sentence in both is shown once, but a number inside
  another sentence of `info` can be read twice in one answer.
- Without `contact`, the customer reads only that the assistant has no answer or is not available.

The checks know English and French only. In another language, an amount next to a currency is still removed,
but most false promises and price comparisons get through.

Under each answer on delivery, the customer reads all your `[[delivery]]` options, with the `postcodes` of those
that have some. The program does not ask for a country, and shows them all to everybody. Say where you deliver in
`delivers_to`, for example "mainland France" or "France, Belgium and Luxembourg": the list then has the heading
"Delivery (mainland France)", or "Livraison (mainland France)" after a question in French. Without it, the heading is
"Delivery (abroad: ask the shop first)". Without any `[[delivery]]`, there is no list and no heading, and `check` warns
you that `delivers_to` is never shown. If an option is for one country only, name the country in `carrier` ("Post,
Belgium").

The notice at the top of the box starts with two sentences: "You are talking to an AI." and "Do not write sensitive
data, such as your health." The program writes them, and no setting removes them: the words of a customer go to the
provider of the model. They are followed by "The shop writes the prices, not the AI." If your shop shows no
prices, or you want other words, write them in `notice`, for example `notice = "It answers from our catalogue."`.
The box shows your text as it is, with no formatting. A line break becomes a space. An empty `notice` stops the
program.

Supported currencies: euro (`€`), dollar (`$`), pound (`£`) and Swiss franc (`CHF`). With any other one in
`price_example`, the program does not start: it could not recognise a price in the sentences of the AI. It also
refuses a catalogue whose prices name another currency than `price_example`. When the prices of the file name no
currency, it cannot see the difference: compare a few with your site.

### Then compare with your site

```bash
uv run priceblind check shop.toml
```

It prints:

- the lines left out, with the reason, and the columns read, ignored and missing. If more than one line in ten
  is unreadable, the whole file is refused;
- how many products have a safety text. If it says 0 and your file has some, their column has another name;
- warnings: a stock status that it does not know, a sale price that is ignored, a type of safety text without its
  text, a product whose `id` is the `item_group_id` of others with another title, `max_age_hours` or `contact` not set,
  `delivers_to` without any `[[delivery]]`, or a model without a limit of tokens. `serve` writes them in its log;
- a dozen prices to compare by hand. This finds systematic mistakes, such as prices without tax. It cannot find
  one wrong price among thousands;
- what customers will be told about your shop: name, language, notice of the box, delivery, `info`,
  `contact`. Look for what is left of the demo.

An unknown setting, an incomplete `[[delivery]]` or a number between quotes stops the program at the start, with
the reason.

### Keep it fresh

Once the program is [on its server](#keep-it-running), `cron` runs the export or the download there every hour, in the
account of the assistant. Type `sudo crontab -u priceblind -e` and add one line. The program looks at the file when
the next question comes.

For a feed, 17 minutes past each hour:

```cron
17 * * * *  cd /home/priceblind/app && curl -fsSR -o feed.xml.new "https://www.your-shop.com/feed.xml" && mv feed.xml.new feed.xml
```

For an SQL file:

```cron
17 * * * *  cd /home/priceblind/app && mysql --batch --default-character-set=utf8mb4 YOUR_DATABASE < prestashop.sql > catalog.tsv.new && mv catalog.tsv.new catalog.tsv
```

This server needs the MySQL client (`sudo apt install default-mysql-client`) and an access to the database. If your host
refuses this access, run the export where it is allowed, and send `catalog.tsv` to this server.

For a file made by hand, there is nothing to run: after each change, copy it to the server again. Below, give
`max_age_hours` more hours than the time between two copies.

**What happens to the prices when a new catalogue file comes, is refused, or does not come?**

![State machine: priceblind does not start with a refused file, a later refused file leaves the previous catalogue in use, and a catalogue that is too old hides the prices](diagrams/catalogue-states.drawio.png)

- A good new file is used from the next question.
- A refused file leaves the previous catalogue in place. The log says why, once.
- When the shop sets `max_age_hours`, an older file hides the prices and the totals.
- At the start, a refused file stops the program. It says why.

Set `max_age_hours` in the settings. When the file is too old, the customer reads "See the price on the product page" in
place of a price. With `-R`, the file keeps the date that your site gives to the feed. If your site gives none, the file
gets the time of the download, and only a download that fails is noticed.

## 2. Give it a model

Any model that can call tools, at an OpenAI-style address or at [the address of Claude](#claude). In `shop.toml`, turn
on the `[model]` section:

```toml
[model]
url = "https://api.mistral.ai/v1"
name = "mistral-small-2603"
key_env = "MISTRAL_API_KEY"      # the name of the environment variable, not the key itself
options = { max_tokens = 600, reasoning_effort = "none" }
```

This is Mistral Small 4, under [its exact name](https://docs.mistral.ai/models/model-cards/mistral-small-4-0-26-03).
Mistral also calls it `mistral-small-latest`, but that name can move to another model, which may refuse these options.
Its [reasoning](https://docs.mistral.ai/inference/conversations/reasoning) is `"none"` or `"high"`.

| Provider | `url` | Tried with priceblind | Notes |
| --- | --- | --- | --- |
| Mistral | `https://api.mistral.ai/v1` | no | the block above, for Mistral Small 4 |
| OpenAI | `https://api.openai.com/v1` | no | use `gpt-6-luna` with `options = { max_completion_tokens = 600, reasoning_effort = "none" }`. At this address, [it calls tools only that way](https://developers.openai.com/api/docs/models/gpt-6-luna) |
| Claude | `https://api.anthropic.com/v1` | yes, 20 calls to `claude-haiku-5-5` | [its own block](#claude), with `api = "anthropic"` |
| Cloudflare Workers AI | `https://api.cloudflare.com/client/v4/accounts/YOUR_ACCOUNT_ID/ai/v1` | yes, one question to `@cf/mistralai/mistral-small-3.1-24b-instruct` | tried with `options = { max_tokens = 1000 }`. The key is an API token: [the benchmarks](../benchmarks/README.md) read it from `CLOUDFLARE_API_TOKEN`. [A part is free each day](https://developers.cloudflare.com/workers-ai/platform/pricing/) |
| Your own machine | `http://localhost:11434/v1` (Ollama) or your llama.cpp or vLLM address | yes, [30 questions to each of two small models](measurements.md) | no `key_env`, nothing leaves your server |

"Yes" says that answers came back, not that they are good: only those of the two small models were graded. "No" says
that the address and the options come from the documentation of the provider, and that no answer was received yet.

**With Cloudflare, keep `shop.toml` private.** The address holds the number of your account, and the program reads it
only from this file. Do not put the file in a public repository, nor in a message where you ask for help.

**Turn the reasoning off.** Many recent models think before they answer, and you pay for these hidden words.
This work does not need them. For Claude, choose [its effort](#claude) instead. [What it costs, model by
model](cost.md), and [how to try a model yourself](../benchmarks/README.md).

**Keep a limit of tokens in `options`.** Without `options`, the program sends `max_tokens = 600`. The `options` that you
write replace it: with `options = { temperature = 0 }`, nothing limits the length of an answer, nor its cost.
[Claude](#claude) refuses a request without `max_tokens`, so there the program does not start.

**A customer waits 90 seconds at most.** This is for the whole question: each call to the model, the second try
after a failure, the searches. Then the box says that the assistant is not available, shows your `contact`, and
nothing more is sent to the model. The program answers 40 questions at once: the next ones wait for their turn
first. For a slow model on your own machine, add for example `timeout = 180` to `[model]`, and keep two values of
part 3 above it: `TimeoutStopSec`, or a restart cuts the answers in progress, and `proxy_read_timeout`, or the
customer sees an error while you still pay for the answer. Behind Cloudflare, stay under 125 seconds: [it stops
there](https://developers.cloudflare.com/fundamentals/reference/connection-limits/), and only its Enterprise plan
can change this.

**Set a monthly spending limit on your provider's site.** It is the only real cap: `max_questions_per_day`
counts questions, not money.

To try your model, give the key to the terminal (Linux and Mac: paste it, then Enter; it is not displayed), and start a
conversation:

```bash
read -rs MISTRAL_API_KEY && export MISTRAL_API_KEY
uv run priceblind chat shop.toml
```

Ask it the twenty questions your customers really ask, before anyone else does.

### Claude

Claude has [its own form of requests](https://platform.claude.com/docs/en/api/messages/create), the Messages API. The
line `api = "anthropic"` chooses it: the program does not guess it from the address.

```toml
[model]
api = "anthropic"
url = "https://api.anthropic.com/v1"
name = "claude-haiku-5-5"
key_env = "ANTHROPIC_API_KEY"
options = { max_tokens = 4000, output_config = { effort = "medium" } }
```

- **`effort`** sets how much the model thinks and writes, so what it costs and how long it takes: `"low"`, `"medium"`,
  `"high"`, `"xhigh"` or `"max"`. Without it, [this model takes
  `"medium"`](https://platform.claude.com/docs/en/build-with-claude/effort). The page of the results calls `"xhigh"`
  "Extra high".
- **`max_tokens`** also counts the hidden words, in each call to the model: 600 would cut answers. A higher effort needs
  more. When the log says that an answer was cut, raise this limit or lower the effort.
- **No `temperature`, `top_p` or `top_k`** in `options`: [this version of the API refuses
  them](https://platform.claude.com/docs/en/api/versioning), so each question would fail.
- **The key** needs one workspace as its scope: [a key for the whole
  organization](https://platform.claude.com/docs/en/get-api-key) asks for a header that the program does not send.
- **A `shop.toml` written before this setting** still works without `api`, in the form of OpenAI. Add the line: Anthropic
  calls the other form [a way to test, not for
  production](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk), and it takes no effort.

## 3. Put it on your page

Before you open the assistant to customers, read [when a model can open](going-live.md).

**What runs on which machine, which files does it read, and how do the machines talk to each other?**

![Deployment: the browser, the server of the shop, the server of the assistant with nginx, priceblind, cron and their files, and the AI provider](diagrams/where-it-runs.drawio.png)

There are four machines:

- **The browser of the customer** gets the page from the shop, and the chat box from the server of the assistant. It
  sends each question there, over HTTPS. It keeps the conversation in the tab.
- **The server of the shop** gives the page, and the product feed or the database.
- **The server of the assistant** runs three programs. nginx, the web server, passes each question to priceblind. cron,
  the timer, starts the command that writes the catalogue file each hour. A file made by hand needs no cron: you copy
  it. priceblind reads the catalogue file and `shop.toml`. It gets the key from `priceblind.env` when it starts. It
  writes the file `log`, if you set one.
- **The provider of the AI** gets the question and the products, without their price, over HTTPS. With a model on your
  own server, no provider gets them.

A try needs no nginx and no cron. Both are for an open shop.

```bash
uv run priceblind demo shop.toml       # for you: chat box and back room side by side
uv run priceblind serve shop.toml      # for your site: the chat box only
```

For the demo, open `http://localhost:25463/`. Both answer on this machine only, and `--port` changes the
number.

For your site, first write the address of your shop in `shop.toml`, above the first `[section]` and exactly as
in the address bar (`https`, `www` or not). It stops other websites from using your assistant, not scripts.

```toml
site = "https://www.your-shop.com"
```

Then `serve` needs a server that is always on, something that starts it again if it stops, HTTPS, and a limit
on requests per visitor. Here is one way, for Debian and Ubuntu.

**Nobody has followed these steps on a real server yet.** The service file passes `systemd-analyze verify`, and the
nginx file passes `nginx -t`. nginx was put in front of the program in a container, with these proxy settings. No test
is on record for the rest: the service started by systemd, the limit on requests, and the certificate.

### Keep it running

Give the assistant its own account, and open a terminal in it:

```bash
sudo useradd --create-home --shell /bin/bash priceblind
sudo -iu priceblind
```

There, install uv and the program:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/tryph0n/priceblind app
cd app
~/.local/bin/uv sync --locked --no-dev
exit
```

Back in your own account, go to the folder of your `shop.toml`. If you tried the program on another computer, send its
files to this server first. Copy your settings and your catalogue with one of these lines:

```bash
sudo install -o priceblind -m 644 shop.toml feed.xml /home/priceblind/app/                     # a feed
sudo install -o priceblind -m 644 shop.toml catalog.tsv prestashop.sql /home/priceblind/app/   # an SQL file
sudo install -o priceblind -m 644 shop.toml catalog.csv /home/priceblind/app/                  # a file made by hand
```

With an SQL file, copy the access to the database too: `sudo install -o priceblind -m 600 ~/.my.cnf /home/priceblind/`.
If the database is on another machine, write its address after `host` in this copy:
`sudo nano /home/priceblind/.my.cnf`.

Then write the key in a file that only the administrator can read, on one line: `MISTRAL_API_KEY=` followed by the key.

```bash
sudo install -m 600 /dev/null /etc/priceblind.env
sudo nano /etc/priceblind.env
```

Create `/etc/systemd/system/priceblind.service`:

```ini
[Unit]
Description=priceblind shop assistant

[Service]
User=priceblind
WorkingDirectory=/home/priceblind/app
EnvironmentFile=/etc/priceblind.env
ExecStart=/home/priceblind/app/.venv/bin/priceblind serve shop.toml
Restart=on-failure
RestartSec=5
# When you stop it, it finishes the answers in progress first. Keep it above the `timeout` of [model].
TimeoutStopSec=120

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now priceblind     # start it, now and each time the server starts
journalctl -u priceblind                   # what it says, errors included
```

[What each message means](#what-the-log-says) is near the end of this guide. Now set [the export or the download of each
hour](#keep-it-fresh).

The service reads only the copy in `/home/priceblind/app/`. Change that one, `sudo nano /home/priceblind/app/shop.toml`,
then type `sudo systemctl restart priceblind`. Run only one: the conversations and
the number of questions of the day are in its memory, and start again from zero when it does.

### HTTPS and a limit

`assistant.your-shop.com` must already point to this server. If you have no web server yet, install nginx, and
certbot, which gets the certificate:

```bash
sudo apt install nginx certbot python3-certbot-nginx
```

Create `/etc/nginx/conf.d/priceblind.conf`:

```nginx
limit_req_zone $binary_remote_addr zone=questions:10m rate=20r/m;

server {
    listen 80;
    listen [::]:80;
    server_name assistant.your-shop.com;

    client_max_body_size 10k;
    proxy_read_timeout 300s;             # the usual 60 seconds are too short: keep it above the `timeout` of [model]
    proxy_set_header Host $host;

    location / {
        proxy_pass http://127.0.0.1:25463;
    }
    location = /ask {
        limit_req zone=questions burst=20 nodelay;     # one question can take two requests
        limit_req_status 429;
        proxy_pass http://127.0.0.1:25463;
    }
}
```

```bash
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d assistant.your-shop.com      # adds HTTPS to this file
```

By default, nginx keeps the address of each visitor in its own access log: to turn it off, add the line
`access_log off;` under `server_name`.

**Do not skip the limit.** Without it, one script can use up the questions of the day in a few seconds. With
it, that takes most of an hour from one address: keep the spending limit of part 2 as well. If your site is
behind Cloudflare or a similar service, all visitors seem to have the same address: [tell nginx which one to
read](https://nginx.org/en/docs/http/ngx_http_realip_module.html) first.

With Apache or Caddy, copy the same settings. They need an extra module for the limit.

### The two lines of your page

```html
<div id="priceblind"></div>
<script async src="https://assistant.your-shop.com/chat.js"></script>
```

Keep `async`: without it, your page waits for the assistant's server, also when that server is down. The box
fills the width of its container and takes the font of your page. The other styles of your theme do not leak into
it, nor its styles into your page: [what you can change](#colours-font-and-height).

On the page of a product, add the id of this product, so that "Is this one quiet?" gets an answer:

```html
<div id="priceblind" data-product="42"></div>
```

- The id is the `id` of your catalogue file, or its `item_group_id` when one page shows all the versions. Prefer the
  `id` when the page knows which version the customer looks at: with the `item_group_id`, the assistant starts from the
  first version in stock, or the first one when none is.
- Your page template writes it, not you by hand: `data-product` must change with the page. It is optional, and an id
  that is not in your catalogue, or is longer than 100 characters, changes nothing. The customer gets no error, and
  neither do you: ask "What is this product?" on one page to check it.
- With each question, the box sends your server the question, the number of the conversation and this id. It sends no
  address, title or text of the page. The browser adds its own headers, as to any request: the box asks it to give the
  address of your site there, and not the one of the page.

[What the assistant does with it](how-it-works-details.md#the-page-of-a-product).

### Colours, font and height

Write these lines in the style sheet of your theme, with your own values, and leave out the ones that you do not need:

```css
#priceblind {
  --priceblind-ink: #5b1a1a;            /* the text, the lines and the buttons */
  --priceblind-paper: #fff8ec;          /* the background */
  --priceblind-font: Georgia, serif;    /* without it: the font of your page */
  min-height: 500px;
}
```

- **Colours:** take two solid colours that are easy to read together, because each one is also written on the other. The
  usual rule is [a contrast of at least 4.5 to 1](https://www.w3.org/TR/WCAG22/#contrast-minimum). The price stays
  black on yellow, in a narrow font.
- **Height:** the box starts at 384 pixels and grows with the conversation, up to 640 pixels, or 80 % of the height of
  the window when that is less. Then the conversation scrolls inside. With `min-height: 500px`, it starts at 500 pixels
  and grows in the same way. With `height: 500px`, it always has this height, and never less than 384 pixels.

### PrestaShop or WordPress

One small file puts the two lines above under the footer of each page, with the id on the page of a product only. It is
not in your theme, so an update of the theme does not remove it. Write your own address in place of
`assistant.your-shop.com`, and do not paste the two lines as well. To create the file, use the file manager of your
host, or FTP.

**PrestaShop 8.2 or later:** create the file `modules/priceblind/priceblind.php`. Then open the Module Manager of your
back office, look for `priceblind` and install it.

```php
<?php
if (!defined('_PS_VERSION_')) {
    exit;
}

class Priceblind extends Module
{
    public function __construct()
    {
        $this->name = 'priceblind';
        $this->version = '1.0.0';
        $this->author = 'Your shop';
        $this->ps_versions_compliancy = ['min' => '8.2.0', 'max' => _PS_VERSION_];
        parent::__construct();
        $this->displayName = 'priceblind';
        $this->description = 'Shows the shop assistant.';
    }

    public function install()
    {
        return parent::install() && $this->registerHook('displayBeforeBodyClosingTag');
    }

    public function hookDisplayBeforeBodyClosingTag()
    {
        $onProduct = $this->context->controller instanceof ProductController;
        $id = $onProduct ? sprintf(' data-product="%d"', Tools::getValue('id_product')) : '';

        // Not registerJavascript: with a media server and no script cache, PrestaShop drops a script of another site.
        return '<div id="priceblind"' . $id . '></div>
            <script async src="https://assistant.your-shop.com/chat.js"></script>';
    }
}
```

**WordPress with WooCommerce:** create the file `wp-content/plugins/priceblind.php`, then activate `priceblind` in the
list of your plugins. It also works with a block theme, which has no `footer.php`.

```php
<?php
/**
 * Plugin Name: priceblind
 */
defined( 'ABSPATH' ) || exit;

add_action( 'wp_enqueue_scripts', function () {
	$args = array( 'strategy' => 'async', 'in_footer' => true );
	wp_enqueue_script( 'priceblind', 'https://assistant.your-shop.com/chat.js', array(), null, $args );
} );

add_action( 'wp_footer', function () {
	$on_product = function_exists( 'is_product' ) && is_product();
	$id         = $on_product ? sprintf( ' data-product="%d"', get_queried_object_id() ) : '';

	echo '<div id="priceblind"' . $id . '></div>';
} );
```

- The id is the number of the product in your shop, as in the [two SQL
  files](#prestashop-or-woocommerce-without-a-feed). It stays the same when the customer chooses a size or a colour. If
  your catalogue comes from a feed, look in it first: the `id` or the `item_group_id` must be this number alone. If it
  is `shop_42`, write `shop_%d` in place of `%d` in the file. Then ask "What is this product?" on one page. If the
  assistant does not describe this product, the id is wrong: no error says it.
- If your shop keeps ready-made pages in a cache, empty it once after this change.
- Tried on 28 December 2026 on test shops: PrestaShop 9.2.2 (themes Hummingbird and Classic) and 8.2.9 (Classic),
  WordPress 7.2.0 with WooCommerce 11.4.1 (themes Ipsum and Storefront). Not tried: several shops or
  several languages in one installation, and page builders.

### If your site has a content security policy

Some sites send a `Content-Security-Policy` header: the list of the addresses that a page may use. To know if yours
does, put the two lines on a page, open it, press F12 and ask the box about a product. The console names each address
that the policy refuses. No such message: skip this part.

Add these addresses to your policy:

| Directive | Address to add | What fails without it |
| --- | --- | --- |
| `script-src` | `https://assistant.your-shop.com` | The box does not appear |
| `connect-src` | `https://assistant.your-shop.com` | The box does not appear: it cannot ask your server anything |
| `img-src` | the address of your product pictures | The box works, but the products have no picture |
| `style-src` | nothing, except for Safari before 16.4 | In these old versions, the box has no colours and no layout |

- The pictures do not come from the assistant. They come from the address in your catalogue, so from your shop or
  its image server. Your policy often has this address already, because your own pages show the same pictures.
- Add each address to the directive that you already have. If you write the same directive twice, the browser
  [ignores the second one](https://www.w3.org/TR/CSP3/#parse-serialized-policy). If a directive is not in your
  policy, the browser uses `default-src` in its place: copy the values of `default-src` in the new directive (not
  `'none'`), then add the address.
- If your `script-src` has `'strict-dynamic'`, the browser [ignores this
  address](https://www.w3.org/TR/CSP3/#strict-dynamic-usage): put the `nonce` of your page on the script tag.
- For Safari before 16.4 (March 2023), `'unsafe-inline'` in `style-src` gives the box its look. It weakens your
  policy for all browsers: we advise against it.

Tried on 28 December 2026 in Chromium 161 and Firefox 162, with a policy that refuses all the rest. Safari itself
was not tried: its old versions were imitated in these two browsers.

### From your own back end

A site with its own Python back end can skip the server and [call the assistant directly](back-end.md).

## 4. Measure what it brings

These settings are already in the file, turned off. Keep them above the first `[section]`:

```toml
link_tags = "utm_source=assistant"         # added to the product links
log = "questions.jsonl"                    # one line per question
max_questions_per_day = 1000               # protects your bill: 1000 also when this line is off
```

- Your analytics tool (Google Analytics, Matomo...) can then show the sales that started with a click in the
  assistant. If a product link of your feed already has one of these names, for example `utm_source=google`,
  your tag replaces it, so that the sale is counted for the assistant and not for the advertisement. The other
  parameters of the link stay as they are. A name in another case (`UTM_SOURCE`) is another parameter, and stays.
- `uv run priceblind report shop.toml` lists what people looked for, and the searches whose words are never
  together in one of your products, each with the nearest product. Either you do not sell it, or your
  description uses other words. It counts only the questions that got an answer: the failures of the model are in
  [what the program says](#what-the-log-says), as `No answer from the model`. On the server, type `sudo -iu priceblind`,
  `cd app`, then `.venv/bin/priceblind report shop.toml`.
- The log keeps the search words chosen by the AI and the products shown. These words can repeat what the
  customer wrote, a name or an illness for example: treat this file as personal data.

**A first estimate, for any shop.** Each month, take the orders that started with a tagged link, multiply by
your margin, and compare with what the assistant costs you. It is only an estimate: some of these people would
have bought anyway, and others come back later without using the link.

**A real proof needs a lot of visitors:** show the assistant to one visitor in two and compare the two halves. It takes
[about 700,000 visitors in each half, in an ordinary case](measurements.md#a-proof-by-visitors).

**One comparison to avoid:** people who used the assistant against people who did not. Those who ask questions
were already more interested, so the assistant would look good even if it did nothing.

## Look after it

### What the log says

Read it with `journalctl -u priceblind`. A question that goes well writes nothing there. After you
correct the key or `shop.toml`, type `sudo systemctl restart priceblind`.

**The program does not start.** systemd tries again every 5 seconds, so the same message comes back until you correct
the cause. For a mistake in the settings or in the catalogue, the message names it, and `check` gives the same one.
`check` does not find these:

| The log says | What to do |
| --- | --- |
| `There is no [model] in the settings file` | [turn on the `[model]` section](#2-give-it-a-model) |
| `The environment variable ... is empty`, or `has a space, a line break or a special character inside` | write the key again in `/etc/priceblind.env`, on one line |
| `Port 25463 is not available` | the program runs already: stop the other one. If another program needs this port, add `--port` and a number to `ExecStart`, and write the same number in the nginx file |
| `The log cannot be written: create its folder` | the account `priceblind` must be able to write the file named after `log` |

**When it starts,** it writes the warnings of [`check`](#then-compare-with-your-site): each one says what to correct.
One more, `site is not set`, means that the chat box stays invisible on your shop: [write its
address](#3-put-it-on-your-page).

**Your catalogue**

| The log says | What it means, and what to do |
| --- | --- |
| `New catalogue ignored, the previous one stays` | The new file is missing, cut or wrong: the reason follows. Customers see the previous products, then no price after `max_age_hours`. Correct the export and run it again |
| `... line(s) left out` | These products are not shown. `check` names them |
| `... products, the previous file had ...` | The new file has fewer products and is used. If you removed none, the export is cut: run it again |
| `... product(s) with a safety text, the previous file had ...` | Fewer products have their safety text. If you removed none, look at the column `consumer_notice` of the export at once |

**The model**

| The log says | What it means, and what to do |
| --- | --- |
| `The provider refused: 401` or `403` | The key is wrong or was stopped: write it again, or make another one |
| `The provider refused: 402` or `429` | No credit left, or too many questions at once: look at your account on the site of the provider |
| `The provider refused: 400`, `404` or `422` | It does not accept the `name`, the `url` or one of the `options`. If you changed none of them, look at your account |
| `The provider refused: 500` or more | A failure on its side: nothing to do, unless it lasts. The program has usually tried twice |
| `The provider sent no answer` | Often no credit left. The code of the provider follows |
| `No answer from the model` | The customer read that the assistant is not available, and your `contact`. The line above it, or the error below it, gives the reason. `TimeoutError`: too slow, see [`timeout`](#2-give-it-a-model) |
| `The answer of the model was cut at max_tokens` | The limit in `options` is too low, or the model thinks before it answers: turn its reasoning off, or raise the limit |
| `The provider stopped the answer` | Its own rules refused this question: the reason follows. The customer read only what the program writes. Rare: nothing to do. Often: try another model |
| `The model wrote no answer` | The customer read only what the program writes. Same causes as the line above |
| `The safety check failed` | The customer read the products and your lines, without the words of the AI. Rare: nothing to do. Often: the model is too slow or refuses, see the lines around |
| `A tool failed` | The AI used a tool in a wrong way, and was told so. Rare: nothing to do. At each question: try another model, or [report the line](https://github.com/tryph0n/priceblind/issues) |

**The limits**

| The log says | What it means, and what to do |
| --- | --- |
| `No more answers today` | `max_questions_per_day` is reached: nobody gets an answer until midnight, on the clock of the server. With many real customers, raise it. Otherwise a script used them: check the [limit of nginx](#https-and-a-limit) |
| `Refused a request from` | A page of another address asked for the assistant. If it is your shop, write this address after `site`. If not, there is nothing to do |
| `The log cannot be written`, with an error below | The disk is full, or the file belongs to another account. Customers still get their answers, but `report` does not count them |

### Update the program

**1. See what is new.** Customers notice nothing:

```bash
sudo -iu priceblind
cd app
git fetch
git log HEAD..origin/main
```

- A long list opens page by page: the space bar shows the next page, `q` leaves it.
- Nothing is shown: there is no new version. Type `exit`, and stop here.
- After a way back (below), the list also shows the version that did not work. If it shows nothing else, stop here too.
- Compare the list with [which change asks for a new test](going-live.md#which-change-asks-for-a-new-test). If a change
  is in the first row of that table, or in doubt, this version waits for the test of the project: type `exit`, and stop
  here. The list starts from the version that runs, so the next time it shows this change again.
- For any other version, go on.

**2. Take the new version.** The first line marks the version that runs, for a way back:

```bash
git tag --force before-update
git switch main
git merge --ff-only origin/main
~/.local/bin/uv sync --locked --no-dev
.venv/bin/priceblind check shop.toml
exit
sudo systemctl restart priceblind
```

- `git merge` takes the version that you listed in step 1, not one published since: it does not fetch again.
- The assistant goes on with the old version until the last line. Read what `check` says before you type it: a new
  version can refuse a setting that the old one accepted.
- Your settings, your catalogue and your log stay as they are. Do not edit the files of the program: Git can then refuse
  the next update.
- If you use one of our SQL files, see if it changed, before `exit`:
  `diff prestashop.sql priceblind/recipes/prestashop.sql` shows your own settings, and what is new.
  With your own prefix (`wp_` in place of `ps_` for WooCommerce):
  `sed 's/ps_/abc_/g' priceblind/recipes/prestashop.sql | diff prestashop.sql -`
  If something is new, make your copy again [as in part 1](#prestashop-or-woocommerce-without-a-feed): copy, your
  settings, then the export.

**If the new version does not work,** go back to the one before:

```bash
sudo -iu priceblind
cd app
git switch --detach before-update
~/.local/bin/uv sync --locked --no-dev
exit
sudo systemctl restart priceblind
```

If this version does not work either, `git reflog` lists the versions that this folder had, the newest first: put the
code at the start of a line (for example `40d0c19`) in place of `before-update`.

### Remove it

**1. Your site first,** so that no page looks for the assistant:

- the two lines of your page. With PrestaShop, uninstall `priceblind` in the Module Manager, then delete the folder
  `modules/priceblind`. With WordPress, deactivate `priceblind` in the list of your plugins, then delete it;
- the lines `#priceblind` of your style sheet, and the addresses that you added to your content security policy;
- the pages kept in a cache: empty it once.

**2. The server.** This deletes your settings, your catalogue and your log: copy what you want to keep before.

```bash
sudo systemctl disable --now priceblind
sudo rm /etc/systemd/system/priceblind.service /etc/priceblind.env
sudo systemctl daemon-reload
sudo crontab -u priceblind -r                   # the export or the download of each hour
sudo userdel --remove priceblind                # the account and its folder: the program, uv, your files
sudo rm /etc/nginx/conf.d/priceblind.conf
sudo nginx -t && sudo systemctl reload nginx
sudo certbot delete --cert-name assistant.your-shop.com
```

nginx and certbot stay installed. The messages of the program stay in the log of the
server, and the visits in the one of nginx, until the server deletes its old logs.

**3. The rest:**

- the key, on the site of the provider: delete it there, a file that is deleted does not stop it;
- the name `assistant.your-shop.com`, where you manage your domain;
- the folder `priceblind` where you tried the program, in your own account, and the access to the database in your
  `.my.cnf`, with its user in the database if you made one;
- the export, if another account or another server runs it, and the file of `log`, if you put it in another folder;
- the assistant and its provider, in your privacy policy.

Tried on 28 December 2026 in a test folder: the update, the way back, and that the program writes nothing outside the
folder of its account. Not run: the restart, and the commands of the removal.

## All the settings

They are all in `shop.toml`. A name that is not in this table stops the program at the start, with a message that gives
the right names. Write the settings without a section first, above `[model]` and `[[delivery]]`.

| Setting | Without it | What it does |
| --- | --- | --- |
| `name` | the program stops | The name of your shop, for the AI and above your own lines in the chat box |
| `catalog` | the program stops | Your product file: `.csv`, `.tsv`, `.txt` or `.xml`. The path starts at the folder of `shop.toml` |
| `price_example` | the program stops | The price 1234.56 as your site writes it, VAT included: `"1 234,56 €"` |
| `language` | `"en"` | The language of your shop, `"en"` or `"fr"`: that of the box, and of an answer when the question is not clearly in one of the two |
| `info` | no rules | Your rules, one on each line. The AI reads them, and your customers read them word for word |
| `contact` | no line | How to reach you, in one line. Your customers read it, the AI does not |
| `delivers_to` | "abroad: ask the shop first" | Where you deliver: the heading of your delivery options |
| `site` | no other site can show the box | The address of your shop, as in the address bar: `"https://www.your-shop.com"` |
| `max_age_hours` | prices of any age are shown | Above this age of the product file, no price is shown |
| `max_questions_per_day` | `1000` | After this number, the assistant is not available until the next day |
| `log` | no file | The file that gets one line for each question, for `priceblind report` |
| `link_tags` | links stay as they are | What is added to the product links, for your analytics: `"utm_source=assistant"` |
| `notice` | "The shop writes the prices, not the AI." | The words after the two fixed sentences ("You are talking to an AI. Do not write sensitive data, such as your health.") at the top of the box |
| `[model]` `url` | the program stops | The address of the provider of the model |
| `[model]` `name` | the program stops | The name that the provider gives to the model |
| `[model]` `api` | `"openai"` | How the provider speaks: `"openai"` for an OpenAI-style address, `"anthropic"` for [the one of Claude](#claude) |
| `[model]` `key_env` | no key is used | The name of the environment variable that holds your key. Never the key itself |
| `[model]` `timeout` | `90` | The seconds that a customer waits at most for one answer |
| `[model]` `options` | `{ max_tokens = 600 }` | What is sent to the model with each question. Yours replace the default ones. The program refuses to start with `model`, `messages`, `system` or `tools` in them: it writes these itself |
| `[[delivery]]` `carrier` | the program stops | The name of a delivery option. Write one `[[delivery]]` block for each |
| `[[delivery]]` `cost` | the program stops | Its price, as a number: `5.90`, or `0` when it is free |
| `[[delivery]]` `days` | the program stops | Its delay: `2`, or a range between quotes, `"3-5"` |
| `[[delivery]]` `postcodes` | no area is shown | The start of the postcodes that it serves, shown beside its name: `["690"]` |

You can leave out a whole `[model]` or `[[delivery]]` block: "the program stops" is for a block that lacks this line.
Without `[model]`, `check` works, but the assistant does not start.

## Legal reminders for the European Union

This is not legal advice.

- People must know that they are talking to an AI ([since 2 August
  2026](https://commission.europa.eu/news-and-media/news/safer-and-more-transparent-ai-2026-08-02_en)). The
  box says so at the top, and no setting removes it: do not contradict it in `notice`. The box also asks, in its
  second sentence, not to write sensitive data such as health, as the
  [CNIL](https://www.cnil.fr/fr/chatbots-les-conseils-de-la-cnil-pour-respecter-les-droits-des-personnes) asks.
- E-mails, card numbers, bank account numbers (IBAN) and phone numbers in their most usual French, British, American
  and international formats are hidden before the question goes to the model. Names and addresses are not, nor a number
  written in another way, nor an American phone number without any space or sign ("2125550123"), because many part
  numbers have ten digits too. A part number that looks like one of the hidden numbers is hidden too.
- A barcode of 13 digits (EAN, ISBN) is hidden like a card number, unless it is the
  [`gtin`](#1-give-it-your-catalogue) of a product of your catalogue: then it goes to the model, and the program finds
  the product. When other digits stand next to it, it can stay hidden. A card or phone number with the same digits as
  one of your barcodes, also with one or two more digits typed apart, would pass too; this is very rare. With no `gtin`
  in the file, each barcode stays hidden. The answer of the model is not hidden: a sentence that writes a number that no
  result holds is removed, except the barcode of the product that it speaks of.
- Mention the assistant and your model provider in your privacy policy.
- With `data-product`, your server also learns on which product page each question is asked. The model provider gets the
  name, the category, the description and the stock of this product with the question, the name and the stock of its
  other versions, and not its id. Your `log` holds the products shown, and not the page.
- The browser of the customer keeps the conversation, so that it is still there on the next page of your shop. It stays
  in the same tab (`sessionStorage`): there is no cookie, and a new tab starts without it. A page opened more than one
  hour after the last answer does not show it any more, and deletes it. "Erase the conversation" deletes it from the
  browser at once, and not from your server.
- Your server keeps each conversation in its memory, without the numbers and e-mails that are hidden. It forgets it one
  hour after its last answer, or up to a minute later, also in a quiet shop where nobody asks anything. On a page that
  stayed open, the customer still sees the old conversation, but the assistant starts a new one. The server also forgets
  the oldest ones when more than 500 conversations are kept, and all of them when the program restarts. It writes no
  question and no answer to a disk. Only the [`log`](#4-measure-what-it-brings) is a file, with the words of the
  searches.
- Mistral may train its models on these questions, with its free plan and with the paid one, until you opt out
  ([by
  plan](https://help.mistral.ai/en/articles/347617-do-you-use-my-user-data-to-train-your-artificial-intelligence-models),
  [how to opt
  out](https://help.mistral.ai/en/articles/455207-can-i-opt-out-of-my-input-or-output-data-being-used-for-training)). By
  default, [OpenAI](https://developers.openai.com/api/docs/guides/your-data) and
  [Anthropic](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training) do not train on what
  goes through their API; OpenAI keeps it for up to 30 days to look for abuse. (Pages read on 26 December 2026.)
- You remain responsible for what your site displays, including the prices of the catalogue file. In France,
  for instance, a shop [must in principle honour the price it displays](https://www.inc-conso.fr/node/18571).
