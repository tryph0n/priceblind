<?php
// Create the hard cases in the PrestaShop demo shop, through PrestaShop's own API.
// Run once, on a throw-away install with the demo products. Product ids are those of the demo data.
require __DIR__ . '/prestashop_boot.php';

const NO_DATE = '0000-00-00 00:00:00';

function special($id, $type, $reduction, $options = [])
{
    $o = $options + ['from' => NO_DATE, 'to' => NO_DATE, 'group' => 0, 'quantity' => 1, 'price' => -1, 'attribute' => 0, 'tax' => 1];
    $s = new SpecificPrice();
    $s->id_product = $id;
    $s->id_product_attribute = $o['attribute'];
    $s->id_shop = $s->id_currency = $s->id_country = $s->id_customer = 0;
    $s->id_group = $o['group'];
    $s->price = $o['price'];
    $s->from_quantity = $o['quantity'];
    $s->reduction = $reduction;
    $s->reduction_tax = $o['tax'];
    $s->reduction_type = $type;
    $s->from = $o['from'];
    $s->to = $o['to'];
    $s->add();
}

function change($id, $fields)
{
    $p = new Product($id);
    foreach ($fields as $name => $value) {
        $p->$name = $value;
    }
    $p->save();
}

function emptyStock($id, $allowOrders)
{
    foreach (Product::getProductAttributesIds($id) as $row) {
        StockAvailable::setQuantity($id, (int) $row['id_product_attribute'], 0);
    }
    StockAvailable::setQuantity($id, 0, 0);
    StockAvailable::setProductOutOfStock($id, $allowOrders);
}

$day = fn (int $offset) => date('Y-m-d H:i:s', time() + $offset * 86400);
$guests = (int) Configuration::get('PS_UNIDENTIFIED_GROUP');
$france = (int) Country::getByIso('FR');

change(6, ['active' => 0]);                                       // disabled
emptyStock(7, 2);                                                 // sold out (shop default: no orders)
emptyStock(17, 1);                                                // out of stock, orders allowed
StockAvailable::setQuantity(8, 0, 3);                             // low stock
change(18, ['visibility' => 'none']);                             // nowhere in the catalogue
change(15, ['visibility' => 'search']);                           // found by search only
change(4, ['visibility' => 'catalog']);                           // found by browsing only
change(13, ['show_price' => 0, 'available_for_order' => 0]);      // price hidden

// Reduced VAT on product 16, plus a price impact on its default combination.
foreach (TaxRulesGroup::getAssociatedTaxRatesByIdCountry($france) as $idGroup => $rate) {
    if (abs($rate - 5.5) < 0.01) {
        change(16, ['id_tax_rules_group' => $idGroup]);
    }
}
$combination = new Combination(Product::getDefaultAttribute(16));
$combination->price = 1.5;
$combination->save();

// Eco tax (French "eco-participation"), taxed with the standard VAT group.
Configuration::updateGlobalValue('PS_USE_ECOTAX', 1);
Configuration::updateGlobalValue('PS_ECOTAX_TAX_RULES_GROUP_ID', 1);
change(14, ['ecotax' => 1.5]);
change(10, ['ecotax' => 1.5]);

special(8, 'amount', 2);                                          // 2 euros off
special(19, 'amount', 2, ['tax' => 0]);                           // 2 euros off, typed without VAT
special(9, 'percentage', 0.3, ['from' => $day(-60), 'to' => $day(-30)]);  // expired
special(10, 'percentage', 0.1, ['from' => $day(-10), 'to' => $day(40)]);  // running
special(11, 'percentage', 0.5, ['quantity' => 10]);               // only from 10 pieces
special(12, 'amount', 0, ['price' => 5.0]);                       // fixed replacement price
special(5, 'percentage', 0.3);                                    // for everyone...
special(5, 'percentage', 0.1, ['group' => $guests]);              // ...but visitors have their own rule, which wins
special(3, 'amount', 0, ['price' => 20.0, 'attribute' => Product::getDefaultAttribute(3)]); // fixed price of one variant

// Visitors get 5 % off one category, on top of the product's own promotion.
$category = (int) (new Product(2))->id_category_default;
$r = new GroupReduction();
$r->id_group = $guests;
$r->id_category = $category;
$r->reduction = 0.05;
$r->add();
echo "done\n";
