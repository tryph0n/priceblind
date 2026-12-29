-- priceblind: public catalogue export for PrestaShop. Read only: one SELECT, SELECT rights are enough.
-- No purchase price, no customer, no order is read.
--
-- Run (change THEIRPREFIX_ to your table prefix; keep it as is if your prefix is the default one):
--   sed 's/ps_/THEIRPREFIX_/g' prestashop.sql | mysql --batch --default-character-set=utf8mb4 THEIRDB > catalog.tsv
--
-- The result is what an anonymous visitor pays for one piece, VAT included. When the variants of a product
-- differ in price, it is the lowest price of those that can be ordered now, with price_is_from = 'yes'.
-- Each variant is priced with its own promotion, so that "from" price really exists.
-- Not handled: modules that change prices, taxes by state or postcode, several taxes added together,
-- cart rules (vouchers), currency conversion (amounts are in the shop's default currency).

SET NAMES utf8mb4;  -- accents, whatever the client and the server
SET @site     = 'https://www.example.com';  -- address of the shop, without a final slash
SET @language = 'fr';                       -- language of titles and descriptions (ISO code)
SET @country  = 'FR';                       -- country of the visitor, decides the VAT rate (ISO code)
SET @shop     = 1;                          -- shop number (1 unless you run several shops)
SET @now      = NOW();                      -- must be the shop's local time: docs/setup.md says how to check it

SELECT
  id, title, description, product_type,
  -- The lowest price that can be ordered now, or the lowest of all when everything is sold out.
  COALESCE(MIN(IF(can_be_ordered, price, NULL)), MIN(price)) AS price,
  availability, link, image_link, mpn, gtin,
  -- 'yes' when the variants differ in price: show "from <price>".
  IF(MIN(price) < MAX(price), 'yes', '') AS price_is_from
FROM (
-- One line per variant, or one for a product without variants.
SELECT
  x.id,
  x.title,
  x.description,
  x.product_type,
  -- Same order as PrestaShop's price engine: VAT, then eco tax, then the promotion, then the visitor group discount.
  CASE WHEN x.price_hidden THEN NULL ELSE CAST(GREATEST(0,
    CASE x.reduction_type
      WHEN 'percentage' THEN (x.net_price * x.vat + x.ecotax) * (1 - x.reduction)
      WHEN 'amount'     THEN x.net_price * x.vat + x.ecotax
                             - x.reduction * IF(x.reduction_tax = 1, 1, x.vat)  -- amount typed without VAT
      ELSE x.net_price * x.vat + x.ecotax
    END * (1 - x.group_discount)) AS DECIMAL(12,2)) END AS price,
  CASE WHEN x.stock_managed = 0 OR x.quantity > 0 THEN 'in_stock'
       WHEN x.orders_allowed = 1 THEN 'backorder'
       ELSE 'out_of_stock' END AS availability,
  x.stock_managed = 0 OR x.variant_quantity > 0 OR x.orders_allowed = 1 AS can_be_ordered,
  x.link,
  x.image_link,
  x.mpn,
  x.gtin
FROM (
  SELECT
    p.id_product AS id,
    l.name AS title,
    COALESCE(NULLIF(l.description, ''), l.description_short) AS description,
    cl.name AS product_type,
    -- "Show price" unchecked, group not allowed to see prices, or catalogue mode without prices.
    (ps.show_price = 0
      OR (cfg.group_feature = 1 AND grp.show_prices = 0)
      OR (cfg.catalog_mode = 1 AND cfg.catalog_prices = 0)) AS price_hidden,
    -- Price before VAT: a promotion may replace it. A variant adds its own price impact,
    -- except when the replacement price was typed for that very variant.
    IF(sp.price >= 0, sp.price, ps.price)
      + IF(sp.price >= 0 AND sp.id_product_attribute > 0, 0, COALESCE(v.price, 0)) AS net_price,
    1 + COALESCE(t.rate, 0) / 100 AS vat,
    IF(v.ecotax > 0, v.ecotax, ps.ecotax) * (1 + COALESCE(e.rate, 0) / 100) AS ecotax,
    sp.reduction_type,
    sp.reduction,
    sp.reduction_tax,
    -- A discount given to the visitor group, for this category or else for the whole shop.
    IF(cfg.group_feature = 1, COALESCE(gr.reduction, grp.reduction / 100, 0), 0) AS group_discount,
    cfg.stock_managed,
    COALESCE(s.quantity, 0) AS quantity,
    COALESCE(sv.quantity, 0) AS variant_quantity,
    -- out_of_stock: 0 = refuse orders, 1 = allow, 2 = use the shop's general setting.
    IF(COALESCE(s.out_of_stock, 2) = 2, cfg.order_out_of_stock, s.out_of_stock) AS orders_allowed,
    -- This address works with or without friendly URLs: PrestaShop redirects to the right page.
    CONCAT(@site, '/index.php?controller=product&id_product=', p.id_product,
           IF(cfg.languages > 1, CONCAT('&id_lang=', g.id_lang), '')) AS link,
    -- PrestaShop stores image 123 as img/p/1/2/3/123.jpg
    IF(i.id_image IS NULL, '', CONCAT(@site, '/img/p/', CONCAT_WS('/',
      NULLIF(SUBSTRING(i.id_image, 1, 1), ''), NULLIF(SUBSTRING(i.id_image, 2, 1), ''),
      NULLIF(SUBSTRING(i.id_image, 3, 1), ''), NULLIF(SUBSTRING(i.id_image, 4, 1), ''),
      NULLIF(SUBSTRING(i.id_image, 5, 1), ''), NULLIF(SUBSTRING(i.id_image, 6, 1), ''),
      NULLIF(SUBSTRING(i.id_image, 7, 1), ''), NULLIF(SUBSTRING(i.id_image, 8, 1), '')),
      '/', i.id_image, '.jpg')) AS image_link,
    COALESCE(p.reference, '') AS mpn,
    COALESCE(p.ean13, '') AS gtin  -- the barcode of the product, not those of its variants
  FROM ps_product p
  -- The shop's settings, on one line. A value set for this shop wins over the general one.
  CROSS JOIN (
    SELECT
      MAX(IF(c.name = 'PS_UNIDENTIFIED_GROUP',       COALESCE(o.value, c.value), NULL)) AS visitor_group,
      MAX(IF(c.name = 'PS_CURRENCY_DEFAULT',         COALESCE(o.value, c.value), NULL)) AS currency,
      MAX(IF(c.name = 'PS_TAX',                      COALESCE(o.value, c.value), NULL)) AS tax_on,
      MAX(IF(c.name = 'PS_ECOTAX_TAX_RULES_GROUP_ID', COALESCE(o.value, c.value), NULL)) AS ecotax_group,
      MAX(IF(c.name = 'PS_SPECIFIC_PRICE_PRIORITIES', REPLACE(COALESCE(o.value, c.value), ';', ','), NULL)) AS priorities,
      COALESCE(MAX(IF(c.name = 'PS_GROUP_FEATURE_ACTIVE',     COALESCE(o.value, c.value), NULL)), 0) AS group_feature,
      COALESCE(MAX(IF(c.name = 'PS_CATALOG_MODE',             COALESCE(o.value, c.value), NULL)), 0) AS catalog_mode,
      COALESCE(MAX(IF(c.name = 'PS_CATALOG_MODE_WITH_PRICES', COALESCE(o.value, c.value), NULL)), 0) AS catalog_prices,
      COALESCE(MAX(IF(c.name = 'PS_STOCK_MANAGEMENT',         COALESCE(o.value, c.value), NULL)), 1) AS stock_managed,
      COALESCE(MAX(IF(c.name = 'PS_ORDER_OUT_OF_STOCK',       COALESCE(o.value, c.value), NULL)), 0) AS order_out_of_stock,
      (SELECT COUNT(*) FROM ps_lang WHERE active = 1) AS languages
    FROM ps_configuration c
    LEFT JOIN ps_configuration o ON o.name = c.name AND o.id_shop = @shop
    WHERE c.id_shop IS NULL AND c.id_shop_group IS NULL
  ) cfg
  JOIN ps_product_shop ps ON ps.id_product = p.id_product AND ps.id_shop = @shop
  -- Codes are compared as bytes so that no database collation can reject the comparison.
  JOIN ps_lang g ON CAST(g.iso_code AS BINARY) = CAST(LOWER(@language) AS BINARY)
  JOIN ps_product_lang l ON l.id_product = p.id_product AND l.id_lang = g.id_lang AND l.id_shop = @shop
  LEFT JOIN ps_category_lang cl ON cl.id_category = ps.id_category_default AND cl.id_lang = g.id_lang AND cl.id_shop = @shop
  LEFT JOIN ps_group grp ON grp.id_group = cfg.visitor_group
  LEFT JOIN ps_product_group_reduction_cache gr ON gr.id_product = p.id_product AND gr.id_group = cfg.visitor_group
  LEFT JOIN ps_product_attribute_shop v ON v.id_product = p.id_product AND v.id_shop = @shop
  -- Stock of the whole product. The row belongs to the shop, or to its group when stock is shared.
  LEFT JOIN ps_stock_available s ON s.id_product = p.id_product AND s.id_product_attribute = 0
    AND (s.id_shop = @shop
         OR (s.id_shop = 0 AND s.id_shop_group = (SELECT id_shop_group FROM ps_shop WHERE id_shop = @shop)))
  -- Stock of the variant, kept in the same place.
  LEFT JOIN ps_stock_available sv ON sv.id_product = p.id_product AND sv.id_shop = s.id_shop
    AND sv.id_shop_group = s.id_shop_group AND sv.id_product_attribute = COALESCE(v.id_product_attribute, 0)
  -- VAT rate of the product's tax group in the visitor's country.
  LEFT JOIN (
    SELECT r.id_tax_rules_group, MAX(tx.rate) AS rate
    FROM ps_tax_rule r
    JOIN ps_tax_rules_group rg ON rg.id_tax_rules_group = r.id_tax_rules_group AND rg.active = 1
    JOIN ps_country k ON k.id_country = r.id_country AND CAST(k.iso_code AS BINARY) = CAST(UPPER(@country) AS BINARY)
    JOIN ps_tax tx ON tx.id_tax = r.id_tax
    WHERE r.id_state = 0 AND r.zipcode_from IN ('', '0')
    GROUP BY r.id_tax_rules_group
  ) t ON t.id_tax_rules_group = ps.id_tax_rules_group AND cfg.tax_on = 1
  -- Same for the eco tax, which has its own tax group.
  LEFT JOIN (
    SELECT r.id_tax_rules_group, MAX(tx.rate) AS rate
    FROM ps_tax_rule r
    JOIN ps_tax_rules_group rg ON rg.id_tax_rules_group = r.id_tax_rules_group AND rg.active = 1
    JOIN ps_country k ON k.id_country = r.id_country AND CAST(k.iso_code AS BINARY) = CAST(UPPER(@country) AS BINARY)
    JOIN ps_tax tx ON tx.id_tax = r.id_tax
    WHERE r.id_state = 0 AND r.zipcode_from IN ('', '0')
    GROUP BY r.id_tax_rules_group
  ) e ON e.id_tax_rules_group = cfg.ecotax_group AND cfg.tax_on = 1
  -- Products that have their own ranking of promotion rules.
  LEFT JOIN (SELECT id_product, REPLACE(priority, ';', ',') AS list FROM ps_specific_price_priority) pr
    ON pr.id_product = p.id_product
  -- The one promotion PrestaShop would apply to a visitor buying one piece today (there can be several).
  LEFT JOIN ps_specific_price sp ON sp.id_specific_price = (
    SELECT z.id_specific_price
    FROM (SELECT 0 AS own UNION ALL SELECT 1) either  -- a rule for all products (number 0) or for this one
    JOIN ps_specific_price z ON z.id_product = either.own * p.id_product  -- quick, unlike IN (0, p.id_product)
    WHERE z.id_product_attribute IN (0, COALESCE(v.id_product_attribute, 0))
      AND z.id_customer = 0 AND z.id_cart = 0 AND z.from_quantity <= 1
      AND z.id_shop IN (0, @shop) AND z.id_currency IN (0, cfg.currency) AND z.id_group IN (0, cfg.visitor_group)
      AND z.id_country IN (0, (SELECT id_country FROM ps_country
                               WHERE CAST(iso_code AS BINARY) = CAST(UPPER(@country) AS BINARY)))
      AND z.`from` <= @now AND (YEAR(z.`to`) = 0 OR z.`to` >= @now)  -- year 0 = no end date
    -- PrestaShop's own ranking. The "score" favours the most targeted rule, in the order set in the back office.
    ORDER BY z.id_product_attribute DESC, z.from_quantity DESC, z.id_specific_price_rule,
        IF(z.id_group = cfg.visitor_group, POW(2, 5 - FIND_IN_SET('id_group', COALESCE(pr.list, cfg.priorities))), 0)
      + IF(z.id_currency = cfg.currency,   POW(2, 5 - FIND_IN_SET('id_currency', COALESCE(pr.list, cfg.priorities))), 0)
      + IF(z.id_country <> 0,              POW(2, 5 - FIND_IN_SET('id_country', COALESCE(pr.list, cfg.priorities))), 0)
      + IF(z.id_shop = @shop,              POW(2, 5 - FIND_IN_SET('id_shop', COALESCE(pr.list, cfg.priorities))), 0) DESC,
      z.`to` DESC, z.`from` DESC
    LIMIT 1)
  -- The default picture.
  LEFT JOIN ps_image_shop i ON i.id_product = p.id_product AND i.id_shop = @shop AND i.cover = 1
  -- Only what a visitor can find: enabled, not set to "visible nowhere",
  -- and filed in at least one active category that visitors may open.
  WHERE ps.active = 1 AND ps.visibility <> 'none' AND p.state = 1
    AND EXISTS (SELECT 1
                FROM ps_category_product cp
                JOIN ps_category c ON c.id_category = cp.id_category AND c.active = 1
                JOIN ps_category_group cg ON cg.id_category = c.id_category
                WHERE cp.id_product = p.id_product AND (cfg.group_feature = 0 OR cg.id_group = cfg.visitor_group))
) x
) line
GROUP BY id, title, description, product_type, availability, link, image_link, mpn, gtin
ORDER BY id;
