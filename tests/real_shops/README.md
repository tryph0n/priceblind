# Testing the SQL exports on real shops

Each export is run on a genuine install and compared with what the shop's own PHP classes compute. Use throw-away
databases only: the case scripts change products and settings. Tested on Ubuntu 24.04, PHP 8.3, MySQL 8.0.46.
Below, `R` is the repository and `W` an empty working directory.
Create `ps`, `wc`, `oc` (utf8mb4) and a user `demo` with password `local-demo-only` that has all rights on them.
`H=127.0.0.1:3306; J=$R/tests/real_shops; SQL=$R/priceblind/recipes; MY="mysql -h127.0.0.1 -uroot"`
The results below are for the versions that their table names, not for the newest code. `pin URL DIR COMMIT` gets one commit:
`pin() { git init -q "$2" && git -C "$2" remote add origin "$1" && git -C "$2" fetch -q --depth 1 origin "$3" &&
git -C "$2" checkout -q FETCH_HEAD; }`
## PrestaShop
    pin https://github.com/PrestaShop/PrestaShop $W/ps cb64d4b3436b31dbbdc342f7dff362eb87e59d02 && cd $W/ps
    composer install --no-dev --ignore-platform-reqs
    mkdir -p themes/hummingbird/assets/{js,css}       # the installer fails without these two files
    touch themes/hummingbird/assets/js/theme.js themes/hummingbird/assets/css/theme.css
    php -d memory_limit=2G install-dev/index_cli.php --domain=localhost:8081 --db_server=$H --db_name=ps \
      --db_user=demo --db_password=local-demo-only --db_create=0 --language=fr --country=fr --name=Demo \
      --email=demo@example.com --password=LocalDemo-2026 --prefix=ps_ --fixtures=1 --step=all --send_email=0
    php $J/prestashop_cases.php $W/ps                 # once
    php $J/prestashop_variants.php $W/ps              # once
    php $J/prestashop_truth.php $W/ps > truth.json
    sed 's#https://www.example.com#http://localhost:8081#' $SQL/prestashop.sql |
      $MY --batch --default-character-set=utf8mb4 ps > export.tsv
    python3 $J/compare.py export.tsv truth.json
## WooCommerce
    pin https://github.com/WordPress/WordPress $W/wp bcc26595b7fb44d6acac215fd42e801ad53adde8
    git init -q $W/woo && cd $W/woo && git remote add origin https://github.com/woocommerce/woocommerce
    git sparse-checkout set plugins/woocommerce packages/php
    git fetch -q --depth 1 --filter=blob:none origin deb975c15a41eb145dc977dc085afb3476d64f15
    git checkout -q FETCH_HEAD && cd plugins/woocommerce
    composer install --no-dev --ignore-platform-reqs
    php bin/generate-feature-config.php               # WooCommerce does not load without it
    ln -s $W/woo/plugins/woocommerce $W/wp/wp-content/plugins/woocommerce
    sed "s/database_name_here/wc/; s/username_here/demo/; s/password_here/local-demo-only/; s/'localhost'/'$H'/; \
      s/'wp_'/'wpfr_'/" $W/wp/wp-config-sample.php > $W/wp/wp-config.php
    for step in wp activate tables; do php -d memory_limit=1G $J/woocommerce_install.php $W/wp $step; done
    php -d memory_limit=1G $J/woocommerce_cases.php $W/wp             # once
    php $J/woocommerce_truth.php $W/wp > truth.json                   # add BE for a Belgian visitor
    sed 's/wp_/wpfr_/g' $SQL/woocommerce.sql |                        # and SET @country = 'BE' in the file
      $MY --batch --default-character-set=utf8mb4 wc > export.tsv
    python3 $J/compare.py export.tsv truth.json
    php $J/woocommerce_option.php $W/wp woocommerce_prices_include_tax no   # then redo truth, export, compare
## OpenCart 3 (source of a third-party product feed)
    pin https://github.com/opencart/opencart $W/oc 7bc7b4d24f8cb5865a8ac861df6e3ffeb52f3c99 && cd $W/oc
    composer install --no-dev --ignore-platform-reqs && cd upload
    cp config-dist.php config.php && cp admin/config-dist.php admin/config.php   # both must exist first
    php install/cli_install.php install --db_hostname 127.0.0.1 --db_username demo --db_password local-demo-only \
      --db_database oc --db_port 3306 --username admin --password local-demo-only --email demo@example.com \
      --http_server http://localhost:8083/
    $MY oc < $J/opencart_enable_feed.sql
    cp $J/opencart_truth.php catalog/controller/extension/feed/priceblind_truth.php
    php -S 127.0.0.1:8083     # then fetch index.php?route=extension/feed/google_base and .../priceblind_truth
## Results (25 December 2026)
| Shop | Version (commit) | Rows exact |
| --- | --- | --- |
| PrestaShop, MySQL 8 and MariaDB 10.11 | 9.3.0 (cb64d4b) | 37 / 37: 30 have variants, 18 have variants with different prices |
| WooCommerce, prices typed with and without VAT, visitor FR and BE | 11.5.0-dev (deb975c), WordPress bcc2659 | 15 / 15 |
| OpenCart built-in feed against OpenCart itself | 3.0.5.2 (7bc7b4d) | 18 / 19, one title keeps `&quot;` |
| GShoppingFlux feed on the PrestaShop above | 1.7.8 (0c300f9; 94a91fd does not parse) | 2 wrong prices in 15 items |

For GShoppingFlux: `pin https://github.com/d1m007/gshoppingflux $W/ps/modules/gshoppingflux 0c300f918ec89ecb9ce38b34019d97793475f917`,
then `bin/console prestashop:module install gshoppingflux`, and open its `cron.php` over HTTP.
## Not covered
Several shops or shared stock, multilingual links, MySQL 5.7, speed of the WooCommerce export on large catalogues, price extensions and modules,
compound or summed taxes, taxes by state or postcode, currency conversion, WooCommerce older than 11.1 (a late
scheduled sale may differ), a PrestaShop product whose categories are all closed to visitors, the clock of a PrestaShop sale (the export reads
`NOW()` or `@now`: no test ran it with a database clock that differs from the shop's), a PrestaShop pack with a part that
is sold out, and the cent of difference that the WooCommerce export can show for a visitor of another country than the
shop's, because its roundings are written again in SQL and only the countries FR and BE were compared. The PrestaShop price is for one piece: a product
with a minimum quantity may show a lower price per piece on the site. The PrestaShop export of 10,000 products with 8
variants each and 2,500 promotions took 4 seconds.

The `gtin` column came after the results above, and no real shop checked it. It ran on MariaDB 10.11 with a few test
products, in the tables that the source of PrestaShop 1.7.0.0 and 9.3.0 creates, and in WooCommerce tables written by
hand.
