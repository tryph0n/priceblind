-- priceblind: public catalogue export for WooCommerce. Read only: one SELECT, SELECT rights are enough.
-- No purchase price, no customer, no order is read.
--
-- Run (change THEIRPREFIX_ to your table prefix; keep it as is if your prefix is the default one):
--   sed 's/wp_/THEIRPREFIX_/g' woocommerce.sql | mysql --batch --default-character-set=utf8mb4 THEIRDB > catalog.tsv
--
-- The price is what an anonymous visitor pays for one piece, VAT included. A variable or grouped product
-- shows its cheapest variant. Not handled: price or tax extensions (dynamic pricing, multi-currency,
-- wholesale), compound taxes, rates by state or postcode. Translated products (WPML, Polylang) appear
-- once per language.

SET NAMES utf8mb4;  -- accents, whatever the client and the server
SET @site    = 'https://www.example.com';  -- public address of the shop, without a final slash
SET @country = 'FR';                       -- country of the visitor, decides the VAT rate (ISO code)

SELECT
  w.ID AS id,
  w.post_title AS title,
  COALESCE(NULLIF(w.post_content, ''), w.post_excerpt) AS description,
  -- One category per product: a sub-category when there is one.
  (SELECT n.name
   FROM wp_term_relationships r
   JOIN wp_term_taxonomy x ON x.term_taxonomy_id = r.term_taxonomy_id AND x.taxonomy = 'product_cat'
   JOIN wp_terms n ON n.term_id = x.term_id
   WHERE r.object_id = w.ID
   ORDER BY x.parent = 0, n.name LIMIT 1) AS product_type,
  CAST(offer.price AS DECIMAL(12,2)) AS price,
  CASE stock.meta_value WHEN 'instock' THEN 'in_stock'
                        WHEN 'onbackorder' THEN 'backorder'
                        ELSE 'out_of_stock' END AS availability,
  -- This address works whatever the permalink settings.
  CONCAT(@site, '/?post_type=product&p=', w.ID) AS link,
  CASE WHEN file.meta_value IS NULL THEN ''
       WHEN file.meta_value LIKE 'http%' THEN file.meta_value  -- media stored elsewhere (offload plugins)
       ELSE CONCAT(@site, '/wp-content/uploads/', file.meta_value) END AS image_link,
  COALESCE(sku.meta_value, '') AS mpn,
  -- The barcode of the product, not those of its variants. Empty before WooCommerce 9.2, which has no such field.
  COALESCE(barcode.meta_value, '') AS gtin,
  -- 'yes' when the variants or group members differ in price: show "from <price>".
  COALESCE(offer.is_from, '') AS price_is_from
FROM wp_posts w
CROSS JOIN (
  SELECT MAX(IF(option_name = 'woocommerce_hide_out_of_stock_items', option_value, NULL)) AS hide_sold_out
  FROM wp_options
) shop
LEFT JOIN wp_postmeta stock ON stock.post_id = w.ID AND stock.meta_key = '_stock_status'
LEFT JOIN wp_postmeta sku   ON sku.post_id = w.ID AND sku.meta_key = '_sku'
LEFT JOIN wp_postmeta barcode ON barcode.post_id = w.ID AND barcode.meta_key = '_global_unique_id'
LEFT JOIN wp_postmeta thumb ON thumb.post_id = w.ID AND thumb.meta_key = '_thumbnail_id'
-- The key is written in two parts so that changing the table prefix with sed does not change it.
LEFT JOIN wp_postmeta file  ON file.post_id = CAST(thumb.meta_value AS UNSIGNED)
                           AND file.meta_key = CONCAT('_wp', '_attached_file')
-- The price, one line per product.
LEFT JOIN (
  SELECT product_id, MIN(total) AS price, IF(MIN(total) < MAX(total), 'yes', '') AS is_from
  FROM (
  SELECT product_id,
    -- VAT, rounded the way WooCommerce does it (two decimals). A visitor from the shop's own country pays
    -- a price typed with VAT unchanged; another country means removing one VAT and adding the other.
    ROUND(CASE WHEN typed_with_vat = 'yes' AND home = visitor THEN amount
               WHEN typed_with_vat = 'yes'
               THEN amount - ROUND(amount * home / (100 + home), 2)
                    + ROUND((amount - ROUND(amount * home / (100 + home), 2)) * visitor / 100, 2)
               ELSE amount + ROUND(amount * visitor / 100, 2) END, 2) AS total
  FROM (
  SELECT item.product_id, tax.typed_with_vat,
    -- WooCommerce (11.1 and later) corrects a scheduled sale that has started or ended
    -- before its daily task has updated the stored price. Do the same.
    CAST(CASE
      WHEN sale.meta_value <> '' AND (dfrom.meta_value > '' OR dto.meta_value > '')
           AND regular.meta_value + 0 > sale.meta_value + 0
      THEN CASE
        WHEN (dfrom.meta_value + 0 > UNIX_TIMESTAMP() OR (dto.meta_value > '' AND dto.meta_value + 0 < UNIX_TIMESTAMP()))
        THEN IF(price.meta_value + 0 = sale.meta_value + 0, regular.meta_value, price.meta_value)
        ELSE IF(price.meta_value + 0 = regular.meta_value + 0, sale.meta_value, price.meta_value)
      END
      ELSE price.meta_value
    END AS DECIMAL(20,6)) AS amount,
    -- VAT rates that apply to this item (0 when it is not taxed).
    CAST(IF(COALESCE(status.meta_value, 'taxable') = 'taxable' AND tax.calculate = 'yes',
            COALESCE(rate.visitor, 0), 0) AS DECIMAL(8,4)) AS visitor,
    CAST(IF(COALESCE(status.meta_value, 'taxable') = 'taxable' AND tax.calculate = 'yes',
            COALESCE(rate.home, 0), 0) AS DECIMAL(8,4)) AS home
  -- What can be bought under each product: itself, its variants, or the members of a group.
  FROM (
    SELECT p.ID AS product_id, p.ID AS item_id, p.ID AS parent_id
    FROM wp_posts p
    WHERE p.post_type = 'product' AND p.post_status = 'publish'
      AND NOT EXISTS (SELECT 1 FROM wp_term_relationships r
                      JOIN wp_term_taxonomy x ON x.term_taxonomy_id = r.term_taxonomy_id AND x.taxonomy = 'product_type'
                      JOIN wp_terms n ON n.term_id = x.term_id AND n.slug IN ('variable', 'grouped')
                      WHERE r.object_id = p.ID)
    UNION ALL
    SELECT v.post_parent, v.ID, v.post_parent
    FROM wp_posts v
    JOIN wp_term_relationships r ON r.object_id = v.post_parent
    JOIN wp_term_taxonomy x ON x.term_taxonomy_id = r.term_taxonomy_id AND x.taxonomy = 'product_type'
    JOIN wp_terms n ON n.term_id = x.term_id AND n.slug = 'variable'
    WHERE v.post_type = 'product_variation' AND v.post_status = 'publish'
    UNION ALL
    SELECT g.ID, c.ID, c.ID
    FROM wp_posts g
    JOIN wp_term_relationships r ON r.object_id = g.ID
    JOIN wp_term_taxonomy x ON x.term_taxonomy_id = r.term_taxonomy_id AND x.taxonomy = 'product_type'
    JOIN wp_terms n ON n.term_id = x.term_id AND n.slug = 'grouped'
    JOIN wp_postmeta members ON members.post_id = g.ID AND members.meta_key = '_children'
    -- The member list is stored as PHP text such as a:2:{i:0;i:12;i:1;i:13;}
    JOIN wp_posts c ON c.post_type = 'product' AND c.post_status = 'publish'
                   AND LOCATE(CONCAT('i:', c.ID, ';'), members.meta_value) > 0  -- quick first filter
                   -- That text also holds positions (i:0, i:1...), which can look like a product number.
                   -- Skip whole "position, product" pairs from the start, so only a product can match.
                   AND members.meta_value REGEXP CONCAT('[{](i:[0-9]+;i:[0-9]+;)*i:[0-9]+;i:', c.ID, ';')
  ) item
  CROSS JOIN (
    SELECT MAX(IF(option_name = 'woocommerce_calc_taxes', option_value, NULL)) AS calculate,
           MAX(IF(option_name = 'woocommerce_prices_include_tax', option_value, NULL)) AS typed_with_vat,
           MAX(IF(option_name = 'woocommerce_hide_out_of_stock_items', option_value, NULL)) AS hide_sold_out
    FROM wp_options
  ) tax
  JOIN wp_postmeta price ON price.post_id = item.item_id AND price.meta_key = '_price' AND price.meta_value <> ''
  LEFT JOIN wp_postmeta regular ON regular.post_id = item.item_id AND regular.meta_key = '_regular_price'
  LEFT JOIN wp_postmeta sale    ON sale.post_id = item.item_id AND sale.meta_key = '_sale_price'
  LEFT JOIN wp_postmeta dfrom   ON dfrom.post_id = item.item_id AND dfrom.meta_key = '_sale_price_dates_from'
  LEFT JOIN wp_postmeta dto     ON dto.post_id = item.item_id AND dto.meta_key = '_sale_price_dates_to'
  LEFT JOIN wp_postmeta sold   ON sold.post_id = item.item_id AND sold.meta_key = '_stock_status'
  -- A variant takes its tax status from its parent, and its tax class too when set to "parent".
  LEFT JOIN wp_postmeta status  ON status.post_id = item.parent_id AND status.meta_key = '_tax_status'
  LEFT JOIN wp_postmeta own_class  ON own_class.post_id = item.item_id AND own_class.meta_key = '_tax_class'
  LEFT JOIN wp_postmeta parent_class  ON parent_class.post_id = item.parent_id AND parent_class.meta_key = '_tax_class'
  -- VAT rates per tax class: for the visitor's country and for the shop's own country.
  LEFT JOIN (
    SELECT tax_rate_class, SUM(visitor) AS visitor, SUM(home) AS home
    FROM (
      -- One rate per priority level, the country's own rate first, else the "all countries" one.
      SELECT t.tax_rate_class, t.tax_rate_priority,
        COALESCE(MAX(IF(CAST(t.tax_rate_country AS BINARY) = CAST(IF(o.based_on = 'base', o.home, UPPER(@country)) AS BINARY),
                        t.tax_rate + 0, NULL)),
                 MAX(IF(t.tax_rate_country = '', t.tax_rate + 0, NULL))) AS visitor,
        COALESCE(MAX(IF(t.tax_rate_country = o.home, t.tax_rate + 0, NULL)),
                 MAX(IF(t.tax_rate_country = '', t.tax_rate + 0, NULL))) AS home
      FROM wp_woocommerce_tax_rates t
      CROSS JOIN (
        SELECT MAX(IF(option_name = 'woocommerce_default_country', SUBSTRING_INDEX(option_value, ':', 1), NULL)) AS home,
               MAX(IF(option_name = 'woocommerce_tax_based_on', option_value, NULL)) AS based_on
        FROM wp_options
      ) o
      WHERE t.tax_rate_state = ''
        AND t.tax_rate_id NOT IN (SELECT tax_rate_id FROM wp_woocommerce_tax_rate_locations)
      GROUP BY t.tax_rate_class, t.tax_rate_priority
    ) per_priority
    GROUP BY tax_rate_class
  ) rate ON rate.tax_rate_class = IF(own_class.meta_value = 'parent', COALESCE(parent_class.meta_value, ''),
                                     COALESCE(own_class.meta_value, ''))
  -- A shop that hides sold-out items does not offer a sold-out variant either.
  WHERE NOT (COALESCE(tax.hide_sold_out, 'no') = 'yes' AND COALESCE(sold.meta_value, '') = 'outofstock')
  ) line
  ) totals
  GROUP BY product_id
) offer ON offer.product_id = w.ID
-- Only what a visitor can find.
WHERE w.post_type = 'product' AND w.post_status = 'publish' AND w.post_password = ''
  -- Hidden from both the shop pages and the search.
  AND (SELECT COUNT(*) FROM wp_term_relationships r
       JOIN wp_term_taxonomy x ON x.term_taxonomy_id = r.term_taxonomy_id AND x.taxonomy = 'product_visibility'
       JOIN wp_terms n ON n.term_id = x.term_id
       WHERE r.object_id = w.ID AND n.slug IN ('exclude-from-catalog', 'exclude-from-search')) < 2
  -- The "hide out of stock items" setting.
  AND NOT (COALESCE(shop.hide_sold_out, 'no') = 'yes' AND COALESCE(stock.meta_value, '') = 'outofstock')
ORDER BY w.ID;
