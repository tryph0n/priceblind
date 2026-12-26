<?php
// Change one WooCommerce setting and drop the cached prices.
// Usage: php woocommerce_option.php <wordpress> <option> <value>
require __DIR__ . '/woocommerce_boot.php';
update_option($argv[2], $argv[3]);
wc_delete_product_transients();
foreach (get_posts(['post_type' => 'product', 'post_status' => 'any', 'numberposts' => -1, 'fields' => 'ids']) as $id) {
    wc_delete_product_transients($id);
}
