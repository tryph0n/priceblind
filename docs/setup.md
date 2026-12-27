# Set it up on your shop

Three steps: give it your catalogue, give it a model, put it on your page. You need Git and
[uv](https://docs.astral.sh/uv/getting-started/installation/), which downloads the rest: Python, and the
libraries of the small web server.

```bash
git clone https://github.com/tryph0n/priceblind
cd priceblind
cp priceblind/demo/shop.toml shop.toml     # edit it: name, catalog, price_example, delivers_to, info
```

Put your catalogue next to `shop.toml`, under the name written after `catalog` (part 1 says how to get one).
Then:

```bash
uv run priceblind check shop.toml
```

Without uv, you need Python 3.11 or later: type `pip install .` in a virtual environment, then the same
commands without `uv run`.

In `info`, write each rule with the usual words of your customers ("Delivery is free from 60 €"): the AI can
only repeat them, and a sentence that says it too differently is removed.

Under each answer on delivery, the customer reads all your `[[delivery]]` options, with the `postcodes` of those
that have some. The program does not ask for a country, and shows them all to everybody. Say where you deliver in
`delivers_to`, for example "mainland France" or "France, Belgium and Luxembourg": the list then has the heading
"Delivery (mainland France)". Without it, the heading is "Delivery (abroad: ask the shop first)". Without any
`[[delivery]]`, there is no list and no heading: `check` warns you. If an option is for one country only, name the
country in `carrier` ("Post, Belgium").

Supported currencies: euro (`€`), dollar (`$`), pound (`£`) and Swiss franc (`CHF`). Any other one in
`price_example` is refused at the start, because the check would not recognise it in the sentences of the AI.

## 1. Give it your catalogue

![Three ways to give the catalogue](img/catalogue.svg)

The program reads one file. It never connects to your database, and it has no code to do so.

### You already have a product feed

If you advertise on Google Shopping, Meta or a price comparison site, you already export a feed (XML, CSV or
tab-separated). Point `catalog` at that file. This is the best option when the feed comes from your shop
software, because the shop has already applied its own taxes and promotions.

Feed modules make mistakes too. On a PrestaShop test shop, a third-party module gave 2 wrong prices out of 15
for products with variants. That is what `check` is for.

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
- It exports the prices of the moment. If a sale ends at noon, the old price goes on until the next export:
  run it every hour rather than every night.

Both files give the same prices as the shop's own engine on the test shops: [how that was
checked](../tests/real_shops/README.md). Modules that change prices are not covered. A product whose sizes or
colours have different prices is shown once, as "From 12.00 €". To show the price of each size, use a feed
with one line per variant.

### Anything else

Make a CSV with one line per product. A spreadsheet is enough, and French or Windows formats are fine (`;`, `1
299,00`, accents). The file must end with a line break, otherwise it is refused, because the export may have
been cut. If yours is complete, add one: `echo >> catalog.csv`. For a home-made shop, ask your developer for
one `SELECT` that returns these columns.

| Column | Needed | Example |
| --- | --- | --- |
| `id` | yes | `4021` |
| `title` | yes | `Steel Mill hand grinder` |
| `description` | strongly advised | what a good salesperson would say about it |
| `product_type` | advised | `Grinders` |
| `price` | no | `89.00`, final price, tax included, one currency for the whole file. Empty or zero means "price on request" |
| `sale_price`, `sale_price_effective_date` | no | `79.00`, `2026-12-26T00:00+0100/2027-01-31T23:59+0100` |
| `availability` | advised | `in_stock`, `out_of_stock`, `preorder`, `backorder` |
| `link`, `image_link` | advised | web addresses |
| `item_group_id` | for variants | the same value for all sizes and colours of one product |
| `price_is_from` | no | `yes` if `price` is the lowest of several |
| `brand`, `mpn`, `color`, `size`, `material` | no | they can be searched |

These are [Google's names](https://support.google.com/merchants/answer/7052112), except `price_is_from`. Any
other column is ignored: your purchase price can stay in the file, the program does not load it.

### Then compare with your site

```bash
uv run priceblind check shop.toml
```

It lists the lines it could not read, then a dozen prices to compare by hand. If more than one line in ten is
unreadable, the whole file is refused. This finds systematic mistakes, such as prices without tax. It cannot
find one wrong price among thousands.

### Keep it fresh

Run the export every hour or every night with `cron`. The program notices the new file by itself. Set
`max_age_hours` in the settings: if the export stops working, the assistant stops showing prices and sends
people to the product page instead.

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
This work does not need them. [What it costs, model by model](cost.md), and [how to measure a model
yourself](../benchmarks/LISEZMOI.md) (in French).

**Set a monthly spending limit on your provider's site.** It is the only real cap: `max_questions_per_day`
counts questions, not money.

Only two open models running on a small machine were tested for this project ([results](measurements.md)). The
table gives the documented addresses of the other providers; try yours with `uv run priceblind chat
shop.toml`.

Then ask it the twenty questions your customers really ask, before anyone else does.

## 3. Put it on your page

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
# When you stop it, it finishes the answers in progress first.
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
    proxy_read_timeout 300s;             # a slow model can take more than the usual 60 seconds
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
<script src="https://assistant.your-shop.com/chat.js"></script>
```

The box fills the width of its container and is at least 384 pixels high. Its style is isolated: your theme
cannot break it, and it cannot break your theme.

### From your own back end

For a site with its own Python back end, skip the server and call the assistant directly:

```python
from priceblind.assistant import Conversation
from priceblind.shop import Shop

shop = Shop("shop.toml")
conversation = Conversation(shop)          # one per visitor
answer = conversation.ask("Which grinder for espresso?")
answer["text"]                             # advice, checked
answer["products"]                         # id, title, price, availability, link, image
```

The limits (questions per day, length, number of conversations) belong to `serve`: here, they are yours to
add.

The `id` is the one of your catalogue. If you already have a product card in your templates, use the `id` and
draw your own card: the price then comes straight from your shop, with no delay at all.

## 4. Measure what it brings

These settings are already in the file, turned off. Keep them above the first `[section]`:

```toml
link_tags = "utm_source=assistant"         # added to the product links
log = "questions.jsonl"                    # one line per question
max_questions_per_day = 1000               # protects your bill
```

- Your analytics tool (Google Analytics, Matomo...) can then show the sales that started with a click in the
  assistant.
- `uv run priceblind report shop.toml` lists what people looked for, and what they looked for that you do not
  sell.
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
  box says so at the top; keep that line.
- E-mails, card numbers and phone numbers (French, British, American and international formats) are hidden
  before the question goes to the model. Names and addresses are not. A part number that looks like a phone
  number is hidden too, but the program still finds the product. Mention the assistant and your model provider
  in your privacy policy.
- You remain responsible for what your site displays, including the prices of the catalogue file. In France,
  for instance, a shop [must in principle honour the price it displays](https://www.inc-conso.fr/node/18571).
