<?php
// Import WooCommerce's official sample products, then create the hard cases through its API.
// Usage: php woocommerce_cases.php <wordpress>
require __DIR__ . '/woocommerce_boot.php';
require ABSPATH . 'wp-admin/includes/admin.php';
require_once WC_ABSPATH . 'includes/import/class-wc-product-csv-importer.php';
require_once WC_ABSPATH . 'includes/admin/importers/class-wc-product-csv-importer-controller.php';
wp_set_current_user(1);

// French shop, prices typed with VAT, a standard and a reduced rate, plus Belgium to test @country.
update_option('woocommerce_default_country', 'FR');
update_option('woocommerce_currency', 'EUR');
update_option('woocommerce_calc_taxes', 'yes');
update_option('woocommerce_prices_include_tax', 'yes');
update_option('woocommerce_tax_display_shop', 'incl');
update_option('woocommerce_default_customer_address', 'base');
update_option('woocommerce_coming_soon', 'no');
foreach ([['FR', '20.0000', ''], ['FR', '5.5000', 'reduced-rate'], ['BE', '21.0000', ''], ['BE', '6.0000', 'reduced-rate']] as [$country, $rate, $class]) {
    WC_Tax::_insert_tax_rate(['tax_rate_country' => $country, 'tax_rate' => $rate, 'tax_rate_name' => 'TVA',
        'tax_rate_priority' => 1, 'tax_rate_class' => $class]);
}

// The official sample file, without its remote pictures (no downloads).
$csv = sys_get_temp_dir() . '/wc_sample_products.csv';
file_put_contents($csv, preg_replace('#https?://[^",]*\.(jpg|png)#', '', file_get_contents(WC_ABSPATH . 'sample-data/sample_products.csv')));
$header = (new WC_Product_CSV_Importer($csv, ['lines' => 1]))->get_raw_keys();
$auto = new ReflectionMethod('WC_Product_CSV_Importer_Controller', 'auto_map_columns');
$auto->setAccessible(true);
$map = $auto->invoke(new WC_Product_CSV_Importer_Controller(), $header);
$result = (new WC_Product_CSV_Importer($csv, ['parse' => true, 'lines' => -1,
    'mapping' => ['from' => $header, 'to' => array_values($map)]]))->import();
echo json_encode(array_map('count', array_filter($result, 'is_array'))), "\n";

$products = wc_get_products(['limit' => -1, 'type' => 'simple', 'orderby' => 'ID', 'order' => 'ASC']);
$next = function (callable $change) use (&$products) {
    $product = array_shift($products);
    $change($product);
    $product->save();
    return $product;
};
$day = fn (int $offset) => time() + $offset * 86400;

$next(fn ($p) => $p->set_status('draft'));
$next(function ($p) { $p->set_stock_status('outofstock'); $p->set_sku(''); });
$next(function ($p) { $p->set_manage_stock(true); $p->set_stock_quantity(3); });
$next(fn ($p) => $p->set_tax_class('reduced-rate'));
$next(fn ($p) => $p->set_catalog_visibility('hidden'));
$next(function ($p) { $p->set_regular_price(''); $p->set_sale_price(''); });
$next(fn ($p) => null);                 // hidden by the sample file itself
$next(fn ($p) => $p->set_catalog_visibility('search'));
$next(fn ($p) => $p->set_catalog_visibility('catalog'));
$next(function ($p) { $p->set_manage_stock(true); $p->set_stock_quantity(0); $p->set_backorders('yes'); });
$next(fn ($p) => $p->set_post_password('secret'));
// Scheduled sale running now.
$next(function ($p) use ($day) {
    $p->set_regular_price('50'); $p->set_sale_price('40');
    $p->set_date_on_sale_from($day(-5)); $p->set_date_on_sale_to($day(20));
});
// Scheduled sale that has ended while the daily task has not run: _price still holds the sale price.
$ended = $next(function ($p) use ($day) {
    $p->set_regular_price('30'); $p->set_sale_price('21');
    $p->set_date_on_sale_from($day(-20)); $p->set_date_on_sale_to($day(20));
});
update_post_meta($ended->get_id(), '_sale_price_dates_to', $day(-2));
wc_delete_product_transients($ended->get_id());
// Scheduled sale that has started while the daily task has not run: _price still holds the regular price.
$started = wc_get_product_id_by_sku('wp-pennant');
foreach (['_regular_price' => '20', '_sale_price' => '16', '_price' => '20', '_sale_price_dates_from' => $day(-1),
    '_sale_price_dates_to' => $day(9)] as $key => $value) {
    update_post_meta($started, $key, $value);
}
wc_delete_product_transients($started);
// A product with a picture (a one-pixel file created here).
$next(function ($p) {
    $upload = wp_upload_bits('pixel.png', null, base64_decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='));
    $attachment = wp_insert_attachment(['post_mime_type' => 'image/png', 'post_title' => 'pixel', 'post_status' => 'inherit'], $upload['file']);
    $p->set_image_id($attachment);
});

// Variable product: its cheapest variant is taxed at the reduced rate.
$variables = wc_get_products(['limit' => -1, 'type' => 'variable', 'orderby' => 'ID', 'order' => 'ASC']);
if (isset($variables[0])) {
    $children = array_map('wc_get_product', $variables[0]->get_children());
    usort($children, fn ($a, $b) => (float) $a->get_price() <=> (float) $b->get_price());
    $children[0]->set_tax_class('reduced-rate');
    $children[0]->save();
    WC_Product_Variable::sync($variables[0]->get_id());
}
// A group with many members. PHP stores the member list with positions (i:0, i:1... i:12), and here some
// positions equal the number of a product that is NOT a member (a cheaper one). It must not be counted.
$members = wc_get_products(['limit' => -1, 'status' => 'publish', 'type' => ['simple', 'external'], 'return' => 'ids',
    'orderby' => 'ID', 'order' => 'ASC']);
// Leave out the password-protected product, whose low price would hide the mistake this case looks for.
$members = array_values(array_filter($members, fn ($id) => !get_post($id)->post_password));
$group = new WC_Product_Grouped();
$group->set_name('Large group');
$group->set_status('publish');
$group->set_children($members);
$group->save();
echo "done\n";
