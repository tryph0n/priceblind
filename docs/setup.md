# Set it up on your shop

This guide is for the person who looks after your site, with a terminal and a small server. The merchant's part is
to write the texts of `info` and `contact`, and to compare a dozen prices.

Three steps: give it your catalogue, give it a model, put it on your page. You need Git and
[uv](https://docs.astral.sh/uv/getting-started/installation/), which downloads the rest: Python, and the
libraries of the small web server.

```bash
git clone https://github.com/tryph0n/priceblind
cd priceblind
cp priceblind/demo/shop.toml shop.toml
```

This copy holds the settings of the demo shop. Go through all of it before you show it to anyone:

- `name`, `catalog`, `price_example`, `delivers_to`, `info`: yours.
- `contact`: off in the demo. Turn it on, with your own phone, address or link.
- `language`: `"en"` or `"fr"`, for the words that the program writes itself.
- `[[delivery]]`: customers see these costs as they are. Replace the three blocks of the demo, or delete them.
- `max_age_hours`: off in the demo. [Turn it on](#keep-it-fresh).

Put your catalogue next to `shop.toml`, under the name written after `catalog` (part 1 says how to get one).
Then:

```bash
uv run priceblind check shop.toml
```

Without uv, you need Python 3.11 or later: type `pip install .` in a virtual environment, then the same
commands without `uv run`.

In `info`, write one rule per line, with the usual words of your customers ("Delivery is free from 60 €"). On
delivery, returns, warranty and discounts, the AI does not state your rules: the program shows your line, word for
word, under the answer, and removes a sentence that gives the rule in other words. It knows the usual wordings only:
"Students get a reduction." gets through. On any other subject, such as opening hours or payment, the AI answers from
your text and your line is usually not shown: a false sentence without a figure ("We open on Sunday.") gets through.
An amount that the AI writes itself is removed on every subject.

In `contact`, write in one line how to reach you: a phone, an address, your hours, a link.

```toml
contact = "Call 04 65 71 00 12, Tuesday to Saturday, 10:00 to 19:00."
```

The program shows this line word for word, at the end of the answer, when a customer asks how to reach you, when the
assistant has no answer or sends the customer to you, and when it is not available. The AI does not read it. [When
it is shown, and what gets through](how-it-works.md#when-the-assistant-has-no-answer).

- It is plain text: a customer cannot click a link in it, so keep the link short.
- Write your phone and your e-mail here, not in `info`. The same sentence in both is shown once, but a number inside
  another sentence of `info` can be read twice in one answer.
- Without `contact`, the customer reads only that the assistant has no answer or is not available.

The checks know English and French only. In another language, an amount next to a currency is still removed,
but most false promises and price comparisons get through.

Under each answer on delivery, the customer reads all your `[[delivery]]` options, with the `postcodes` of those
that have some. The program does not ask for a country, and shows them all to everybody. Say where you deliver in
`delivers_to`, for example "mainland France" or "France, Belgium and Luxembourg": the list then has the heading
"Delivery (mainland France)". Without it, the heading is "Delivery (abroad: ask the shop first)". Without any
`[[delivery]]`, there is no list and no heading, and `check` warns you that `delivers_to` is never shown. If an
option is for one country only, name the country in `carrier` ("Post, Belgium").

The notice at the top of the box starts with "You are talking to an AI." The program writes these words, and no
setting removes them. They are followed by "It never sees prices: the shop writes them." If your shop shows no
prices, or you want other words, write them in `notice`, for example `notice = "It answers from our catalogue."`.
The box shows your text as it is, with no formatting. A line break becomes a space. An empty `notice` stops the
program.

Supported currencies: euro (`€`), dollar (`$`), pound (`£`) and Swiss franc (`CHF`). With any other one in
`price_example`, the program does not start: it could not recognise a price in the sentences of the AI. It also
refuses a catalogue whose prices name another currency than `price_example`. When the prices of the file name no
currency, it cannot see the difference: compare a few with your site.

## 1. Give it your catalogue

![Three ways to give the catalogue](img/catalogue.svg)

The program reads one file. It never connects to your database, and it has no code to do so.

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

Your hosting company or IT person runs one read-only SQL file with the ordinary MySQL client:

```bash
mysql --batch --default-character-set=utf8mb4 YOUR_DATABASE < priceblind/recipes/prestashop.sql > catalog.tsv.new \
  && mv catalog.tsv.new catalog.tsv
```

- Edit the few settings at the top of the file first (site address, country, language).
- If your tables do not start with `ps_` (or `wp_` for WooCommerce), change the prefix: `sed 's/ps_/abc_/g'
  prestashop.sql | mysql ...`
- The file reads products, prices, taxes and stock status. No customer, no order, no purchase price.
- It exports no safety text. The program reads them in a column that you add: [Warnings and safety
  information](#warnings-and-safety-information).
- It exports the prices of the moment. If a sale ends at noon, the old price goes on until the next export:
  run it every hour rather than every night.

Both files give the same prices as the shop's own engine on the test shops: [how that was
checked](../tests/real_shops/README.md). Modules that change prices are not covered. A product whose sizes or
colours have different prices is shown once, as "From 12.00 €". To show the price of each size, use a feed
with one line per variant.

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
| `product_type` | advised | `Grinders` |
| `price` | no | `89.00`, final price, tax included, one currency for the whole file. `1 299,00`, `1.299,00` and `€1,299.00` are read too; `1,299` alone is unclear, so the line is left out. Empty or zero means "price on request" |
| `sale_price`, `sale_price_effective_date` | no | `79.00`, `2026-12-26T00:00+0100/2027-01-31T23:59+0100`. Without `+0100`, the time is read as UTC, [as Google does](https://support.google.com/merchants/answer/6324460). A sale price must be below the `price`, [as Google asks](https://support.google.com/merchants/answer/6324471): a sale price above it is ignored, and one with no `price` shows "price on request". `check` and `serve` count them |
| `availability` | advised | `in_stock`, `out_of_stock`, `preorder`, `backorder`. Empty counts as in stock, any other word does not |
| `link`, `image_link` | advised | web addresses |
| `item_group_id` | for variants | the same value for all sizes and colours of one product. Under one that is sold out, the customer reads [which others are in stock](how-it-works.md#a-version-that-is-sold-out) |
| `price_is_from` | no | `yes` if `price` is the lowest of several |
| `consumer_notice` | for a product with a warning | `safety_warning:"Flammable. Keep away from heat."`, or the text alone. Several columns can have this name: see [Warnings and safety information](#warnings-and-safety-information) |
| `brand`, `mpn`, `color`, `size`, `material` | no | they can be searched |

These are [Google's names](https://support.google.com/merchants/answer/7052112), except `price_is_from`. Any
other column is ignored: your purchase price can stay in the file, the program does not load it.

A text with the separator or a line break needs quotes around it, and a quote inside it is written twice, as a
spreadsheet does ([RFC 4180](https://www.rfc-editor.org/rfc/rfc4180#section-2)). When a closing quote is missing, the
text can go on into the next products, with their purchase prices. The whole file is then refused, with the number of the
line. The program recognises the next product by a price with decimals or a currency, a stock status such as `in_stock`,
or an address that starts with `https://`, with no space before them. When the last product that is joined has none of
these, there is no error. So write `89.00` or `89 EUR` rather than `89`, and fill `availability` and `link`. A right text
that ends with a table of prices or of numbers with decimals, with no space after the separators, can be refused too:
add a line break at the end of this text.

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

- **A comma or a line break in the text:** a spreadsheet writes the quotes that a CSV file needs. By hand, write
  `"safety_warning":"Flammable, toxic."` on one line, or `"Flammable, toxic."` for a text alone, with each quote inside
  the text written twice. A type with a text of several lines needs the form of a spreadsheet, one cell between quotes:

  ```text
  12,Contact glue,"safety_warning:""Flammable.
  Keep away from heat."""
  ```

  - **No closing quote on the line:** the whole file is refused, with the number of the line. The website keeps the
    previous catalogue.
  - **No quotes at all:** a comma gives a column too many, and the product is left out. A line break in the last column
    cuts the text in two: if the second half is a faulty line, `check` names it and the product before it, and both are
    left out. So a right product just before a faulty line can be left out too.
  - **What nothing shows:** a second half with all the columns of a product, or a comma in a line where a column is
    missing. The customer then reads half of the text. Do not put `consumer_notice` in the first column: there, a line
    break without quotes always leaves the second half with its product, and `check` names only the first half.
- **HTML:** bold, italics and other tags of style are removed, a line break stays, and a link becomes its words and
  its address, which nobody can click. Any other tag is shown as you wrote it.
- **Length:** the program never shortens a text. Google takes 1,000 characters. Up to 200 characters for one product,
  the chat box shows the text at once. A longer one is always folded, so that the prices stay on the screen of a
  phone. One line stays visible and names what is folded: "Safety warning: read the text". A click opens the text, and
  the line becomes "Safety warning: hide the text". The regulation above asks that the offer shows a warning "clearly
  and visibly", and does not say if a click is allowed: one more reason to write the text on your product page.

The two SQL files for PrestaShop and WooCommerce do not export these texts, because each shop keeps them in its own
place. Ask your IT person to add a column with the name `consumer_notice`.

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
- what customers will be told about your shop: name, language, first sentence of the box, delivery, `info`,
  `contact`. Look for what is left of the demo.

An unknown setting, an incomplete `[[delivery]]` or a number between quotes stops the program at the start, with
the reason.

### Keep it fresh

Run the export or the download every hour with `cron`, from the account that owns the folder (`crontab -e`).
The program notices the new file by itself. For a feed, 17 minutes past each hour:

```cron
17 * * * *  cd /home/priceblind/app && curl -fsSR -o feed.xml.new "https://www.your-shop.com/feed.xml" && mv feed.xml.new feed.xml
```

Set `max_age_hours` in the settings: if the export stops working, the assistant stops showing prices and sends
people to the product page instead. With `-R`, the file keeps the date that your site gives to the feed. If
your site gives none, the file gets the time of the download, and only a download that fails is noticed.

## 2. Give it a model

Any model with an OpenAI-style address that can call tools. In `shop.toml`, turn on the `[model]` section:

```toml
[model]
url = "https://api.mistral.ai/v1"
name = "mistral-small-latest"
key_env = "MISTRAL_API_KEY"      # the name of the environment variable, not the key itself
```

| Provider | `url` | Notes |
| --- | --- | --- |
| Mistral | `https://api.mistral.ai/v1` | with Mistral Small, add `options = { max_tokens = 600, reasoning_effort = "none" }` |
| OpenAI | `https://api.openai.com/v1` | use `gpt-6-luna` with `options = { max_completion_tokens = 600, reasoning_effort = "none" }`. At this address, [it calls tools only that way](https://developers.openai.com/api/docs/models/gpt-6-luna) |
| Claude | `https://api.anthropic.com/v1` | Anthropic calls this address [a way to test, not for production](https://platform.claude.com/docs/en/api/openai-sdk) |
| Your own machine | `http://localhost:11434/v1` (Ollama) or your llama.cpp or vLLM address | no `key_env`, nothing leaves your server |

**Turn the reasoning off.** Many recent models think before they answer, and you pay for these hidden words.
This work does not need them. [What it costs, model by model](cost.md), and [how to try a model
yourself](../benchmarks/README.md).

**Keep a limit of tokens in `options`.** Without `options`, the program sends `max_tokens = 600`. The `options` that you
write replace it: with `options = { temperature = 0 }`, nothing limits the length of an answer, nor its cost.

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

Only two open models running on a small machine were tested for this project ([results](measurements.md)). The
table gives the documented addresses of the other providers. To try yours, give the key to the terminal (Linux
and Mac: paste it, then Enter; it is not displayed), and start a conversation:

```bash
read -rs MISTRAL_API_KEY && export MISTRAL_API_KEY
uv run priceblind chat shop.toml
```

Ask it the twenty questions your customers really ask, before anyone else does.

## 3. Put it on your page

Before you open the assistant to customers, read [when a model can open](going-live.md).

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

Back in your own account, copy your settings and your catalogue, then write the key in a file that only the
administrator can read, on one line: `MISTRAL_API_KEY=` followed by the key.

```bash
sudo install -o priceblind -m 644 shop.toml catalog.csv /home/priceblind/app/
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

After a change in `shop.toml`, type `sudo systemctl restart priceblind`. Run only one: the conversations and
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
fills the width of its container and is at least 384 pixels high. It takes the font of your page. The other
styles of your theme do not leak into it, nor its styles into your page.

On the page of a product, add the id of this product, so that "Is this one quiet?" gets an answer:

```html
<div id="priceblind" data-product="42"></div>
```

- The id is the `id` of your catalogue file, or its `item_group_id` when one page shows all the versions. Prefer the `id`
  when the page knows which version the customer looks at: with the `item_group_id`, the assistant starts from the first
  version in stock, or the first one when none is.
- Your page template writes it, not you by hand: `data-product` must change with the page. It is optional, and an id that
  is not in your catalogue, or is longer than 100 characters, changes nothing. The customer gets no error, and neither
  do you: ask "What is this product?" on one page to check it.
- With each question, the box sends your server the question, the number of the conversation and this id. It sends no
  address, title or text of the page. The browser adds its own headers, as to any request: the box asks it to give the
  address of your site there, and not the one of the page.

[What the assistant does with it](how-it-works.md#the-page-of-a-product).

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

- The id is the number of the product in your shop, as in the [two SQL files](#prestashop-or-woocommerce-without-a-feed).
  It stays the same when the customer chooses a size or a colour. If your catalogue comes from a feed, look in it first:
  the `id` or the `item_group_id` must be this number alone. If it is `shop_42`, write `shop_%d` in place of
  `%d` in the file. Then ask "What is this product?" on one page. If the assistant does not describe this product,
  the id is wrong: no error says it.
- If your shop keeps ready-made pages in a cache, empty it once after this change.
- Tried on 28 December 2026 on test shops: PrestaShop 9.2.2 (themes Hummingbird and Classic) and 8.2.9 (Classic),
  WordPress 7.2.0 with WooCommerce 11.4.1 (themes Ipsum and Storefront). Not tried: several shops or
  several languages in one installation, and page builders.

### From your own back end

For a site with its own Python back end, skip the server and call the assistant directly:

```python
from priceblind.assistant import Conversation
from priceblind.shop import Shop

shop = Shop("shop.toml")
conversation = Conversation(shop)          # one per visitor
answer = conversation.ask("Which grinder for espresso?")
answer["text"]                             # advice, checked, sometimes with the real price at the end
answer["products"]                         # id, title, price, availability, versions_in_stock, link, image, note,
                                           # safety_texts
answer["delivery"]                         # carrier, cost, days: when the customer asks about delivery
answer["total"]                            # of the products that the customer wants together, or ""
answer["info"]                             # the lines of `info` that the question is about
answer["contact"]                          # the line `contact`, to show last when the customer needs it, or ""
```

Your page can receive the whole answer: it holds only what a customer may read. The sentences that the program
removed are not in it, because they can hold a false price. For your own logs, read them in
`conversation.checked` after `ask`: each sentence of the AI for the last question, with the reason when it was
removed, or `None`. Never send `conversation.checked`, `conversation.messages` or `conversation.safety_check` to a page:
they can hold a false price or unsafe advice. Ask one question at a time in a conversation: two at once mix their
messages.

When the model does not answer, `ask` raises an error, a `TimeoutError` after the `timeout` of `[model]`. Show a
sentence of yours, for example `shop.labels["error"]`, then `shop.contact`. The failed question is forgotten, and
the next one works.

The limits (questions per day, length, number of conversations) belong to `serve`: here, they are yours to
add. So is the sentence that says it is an AI: show `shop.labels["notice"]` before the
first question.

On the page of a product, give its `id` or its `item_group_id` too:
`conversation.ask("Is this one quiet?", product="42")`.

The `id` of a product in the answer is the one of your catalogue. If you already have a product card in your templates,
use the `id` and draw your own card: the price then comes straight from your shop, with no delay at all.
`answer["text"]` can also hold the price of the product, from the catalogue file: when this file is late, the two differ.

Draw the `safety_texts` of each product too, whole and next to it: `kind` is the heading, or "", and `text` the
words of your file. Write them as text, not as HTML. `versions_in_stock` is a ready sentence for a product that is sold
out, or "".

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
  description uses other words. It counts only the questions that got an answer: each failure of the model is in
  `journalctl -u priceblind`, as `No answer from the model`.
- The log keeps the search words chosen by the AI and the products shown. These words can repeat what the
  customer wrote, a name or an illness for example: treat this file as personal data.

**A first estimate, for any shop.** Each month, take the orders that started with a tagged link, multiply by
your margin, and compare with what the assistant costs you. It is only an estimate: some of these people would
have bought anyway, and others come back later without using the link.

**A real proof needs a lot of visitors.** The usual way is to show the assistant to one visitor in two and
compare all the visitors of each half. But most visitors ask nothing, so the effect is diluted. Suppose that 2
% of your visitors buy, that 5 % ask a question, and that it goes [as in the
study](measurements.md#the-business-figures-quoted-in-the-readme): the whole shop goes from 2 % to 2.07 %. You
would need about 700,000 visitors in each half to see it. With fewer, the test will probably say nothing, and
that will not mean that the assistant is useless.

**One comparison to avoid:** people who used the assistant against people who did not. Those who ask questions
were already more interested, so the assistant would look good even if it did nothing.

## Legal reminders for the European Union

This is not legal advice.

- People must know that they are talking to an AI ([since 2 August
  2026](https://commission.europa.eu/news-and-media/news/safer-and-more-transparent-ai-2026-08-02_en)). The
  box says so at the top, and no setting removes it: do not contradict it in `notice`.
- E-mails, card numbers, bank account numbers (IBAN) and phone numbers in their most usual French, British, American
  and international formats are hidden before the question goes to the model. Names and addresses are not, nor a number
  written in another way, nor an American phone number without any space or sign ("2125550123"), because many part
  numbers have ten digits too. A part number that looks like one of the hidden numbers is hidden too, and so is a bar
  code of 13 digits (EAN, ISBN), which looks like a card number: the program then finds the product only when its name
  holds this number and the question holds another word of the name. Mention the assistant and your model provider in
  your privacy policy.
- With `data-product`, your server also learns on which product page each question is asked. The model provider gets the
  name, the category, the description and the stock of this product with the question, the name and the stock of its
  other versions, and not its id. Your `log` holds the products shown, and not the page.
- Mistral may train its models on these questions, with its free plan and with the paid one, until you opt out
  ([by plan](https://help.mistral.ai/en/articles/347617-do-you-use-my-user-data-to-train-your-artificial-intelligence-models),
  [how to opt out](https://help.mistral.ai/en/articles/455207-can-i-opt-out-of-my-input-or-output-data-being-used-for-training)).
  By default, [OpenAI](https://developers.openai.com/api/docs/guides/your-data) and
  [Anthropic](https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training) do not train on
  what goes through their API; OpenAI keeps it for up to 30 days to look for abuse. (Pages read on 26 December
  2026.)
- You remain responsible for what your site displays, including the prices of the catalogue file. In France,
  for instance, a shop [must in principle honour the price it displays](https://www.inc-conso.fr/node/18571).
