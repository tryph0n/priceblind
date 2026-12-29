<?php
// Dump what an anonymous visitor gets, computed by WooCommerce itself, as JSON.
// Usage: php woocommerce_truth.php <wordpress> [visitor country]
require __DIR__ . '/woocommerce_boot.php';
wp_set_current_user(0);
WC()->initialize_session();
WC()->initialize_cart();
if (isset($argv[2])) {
    WC()->customer->set_billing_location($argv[2]);
    WC()->customer->set_shipping_location($argv[2]);
}

// The price with VAT, whatever the shop is set to display.
$price = fn (WC_Product $p) => $p->get_price() === '' ? null : round((float) wc_get_price_including_tax($p), 2);
// Cross-check with the function the templates use.
if (get_option('woocommerce_tax_display_shop') === 'incl') {
    $price = fn (WC_Product $p) => $p->get_price() === '' ? null : round((float) wc_get_price_to_display($p), 2);
}

$out = [];
$ids = get_posts(['post_type' => 'product', 'post_status' => 'publish', 'has_password' => false,
    'fields' => 'ids', 'numberposts' => -1, 'orderby' => 'ID', 'order' => 'ASC']);
foreach ($ids as $id) {
    $p = wc_get_product($id);
    // Findable: by browsing or by search, according to WooCommerce.
    if ($p->get_catalog_visibility() === 'hidden'
        || (get_option('woocommerce_hide_out_of_stock_items') === 'yes' && !$p->is_in_stock())) {
        continue;
    }
    // Variable and grouped products: lowest and highest price of what can be bought.
    $from = '';
    if ($p->is_type('variable') && get_option('woocommerce_tax_display_shop') === 'incl') {
        // WooCommerce's own range, the one behind "15,00 - 20,00" on the shop pages.
        $low = $p->get_variation_price('min', true);
        $high = $p->get_variation_price('max', true);
        $value = $low === '' ? null : round((float) $low, 2);
        $from = round((float) $low, 2) < round((float) $high, 2) ? 'yes' : '';
    } elseif ($p->is_type('variable') || $p->is_type('grouped')) {
        $children = array_filter(array_map('wc_get_product', $p->is_type('variable') ? $p->get_visible_children() : $p->get_children()),
            fn ($c) => $c && $c->get_status() === 'publish' && $c->get_price() !== ''
                && (get_option('woocommerce_hide_out_of_stock_items') !== 'yes' || $c->is_in_stock()));
        $prices = array_map($price, $children);
        $value = $prices ? min($prices) : null;
        $from = $prices && min($prices) < max($prices) ? 'yes' : '';
    } else {
        $value = $price($p);
    }
    $file = $p->get_image_id() ? get_post_meta($p->get_image_id(), '_wp_attached_file', true) : '';
    $out[] = [
        'id' => (string) $id,
        'title' => $p->get_name(),
        'category' => wp_get_post_terms($id, 'product_cat', ['fields' => 'names']),
        'price' => $value,
        'price_is_from' => $from,
        'availability' => ['instock' => 'in_stock', 'onbackorder' => 'backorder', 'outofstock' => 'out_of_stock'][$p->get_stock_status()],
        'reference' => (string) $p->get_sku(),
        'gtin' => (string) $p->get_global_unique_id(),
        'image' => $file ? 'wp-content/uploads/' . $file : '',
        'type' => $p->get_type(),
    ];
}
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT), "\n";
