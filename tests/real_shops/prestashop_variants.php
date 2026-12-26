<?php
// Create products with variants, through PrestaShop's own API. Run once, after prestashop_cases.php.
require __DIR__ . '/prestashop_boot.php';

$sizes = array_column(Db::getInstance()->executeS('SELECT id_attribute FROM ' . _DB_PREFIX_ . 'attribute ORDER BY id_attribute'), 'id_attribute');
$day = fn (int $offset) => date('Y-m-d H:i:s', time() + $offset * 86400);

// Each variant: price added to the 10 euros of the product, stock, other fields. The first one is the default.
// Each promotion: variant (null for all of them), type, reduction, other fields.
$cases = [
    'different prices' => [[[0, 5], [5, 5], [12, 5]]],
    'the default is not the cheapest' => [[[5, 5], [0, 5], [12, 5]]],
    'one variant costs less' => [[[0, 5], [-3, 5]]],
    'same price' => [[[0, 5], [0, 5], [0, 5]]],
    'promotion on one variant only' => [[[0, 5], [0, 5], [0, 5]], [[1, 'percentage', 0.3]]],
    'promotion that makes the dearest the cheapest' => [[[0, 5], [10, 5]], [[1, 'percentage', 0.8]]],
    'promotion that makes all prices equal' => [[[0, 5], [10, 5]], [[1, 'amount', 10, ['reduction_tax' => 0]]]],
    'fixed price of one variant' => [[[0, 5], [10, 5]], [[1, 'amount', 0, ['price' => 4]]]],
    'promotion for all, and a better one for one variant' => [[[0, 5], [0, 5]], [[null, 'percentage', 0.1], [1, 'percentage', 0.2]]],
    'promotion for all, and a worse one for one variant' => [[[0, 5], [0, 5]], [[null, 'percentage', 0.2], [1, 'percentage', 0.1]]],
    'expired promotion on one variant' => [[[0, 5], [0, 5]], [[1, 'percentage', 0.3, ['from' => $day(-60), 'to' => $day(-30)]]]],
    'future promotion on one variant' => [[[0, 5], [0, 5]], [[1, 'percentage', 0.3, ['from' => $day(300), 'to' => $day(330)]]]],
    'promotion on one variant from 10 pieces' => [[[0, 5], [0, 5]], [[1, 'percentage', 0.3, ['from_quantity' => 10]]]],
    'eco tax on one variant' => [[[0, 5], [0, 5, ['ecotax' => 2]]]],
    'the cheapest is sold out' => [[[0, 0], [5, 5], [12, 5]]],
    'only the dearest is left' => [[[0, 0], [5, 0], [12, 5]]],
    'promotion on a sold out variant' => [[[0, 5], [0, 0]], [[1, 'percentage', 0.3]]],
    'all sold out' => [[[0, 0], [5, 0]]],
    'sold out, orders allowed' => [[[0, 0], [5, 5]], [], ['out_of_stock' => 1]],
    'price hidden' => [[[0, 5], [5, 5]], [], ['show_price' => 0, 'available_for_order' => 0]],
];

foreach ($cases as $name => $case) {
    [$variants, $promotions, $options] = $case + [1 => [], 2 => []];
    $p = new Product();
    foreach (Language::getIDs() as $language) {
        $p->name[$language] = "Variants: $name";
        $p->link_rewrite[$language] = Tools::str2url($name);
    }
    $p->product_type = 'combinations';
    $p->price = 10;
    $p->id_tax_rules_group = 1;
    $p->id_category_default = (int) (new Product(8))->id_category_default;
    foreach (array_diff_key($options, ['out_of_stock' => 0]) as $field => $value) {
        $p->$field = $value;
    }
    $p->add();
    $p->addToCategories([$p->id_category_default]);

    $ids = [];
    foreach ($variants as $i => $variant) {
        $c = new Combination();
        $c->id_product = $p->id;
        $c->price = $variant[0];
        $c->minimal_quantity = 1;
        $c->default_on = $i === 0;
        foreach ($variant[2] ?? [] as $field => $value) {
            $c->$field = $value;
        }
        $c->add();
        $c->setAttributes([$sizes[$i]]);
        StockAvailable::setQuantity($p->id, $c->id, $variant[1]);
        $ids[] = $c->id;
    }
    StockAvailable::setProductOutOfStock($p->id, $options['out_of_stock'] ?? 2);

    foreach ($promotions as $promotion) {
        $s = new SpecificPrice();
        $s->id_product = $p->id;
        $s->id_product_attribute = $promotion[0] === null ? 0 : $ids[$promotion[0]];
        $s->id_shop = $s->id_currency = $s->id_country = $s->id_customer = $s->id_group = 0;
        $s->reduction_type = $promotion[1];
        $s->reduction = $promotion[2];
        foreach (($promotion[3] ?? []) + ['price' => -1, 'from_quantity' => 1, 'reduction_tax' => 1,
            'from' => '0000-00-00 00:00:00', 'to' => '0000-00-00 00:00:00'] as $field => $value) {
            $s->$field = $value;
        }
        $s->add();
    }
}
echo count($cases), " products\n";
