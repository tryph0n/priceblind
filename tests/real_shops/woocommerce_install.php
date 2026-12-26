<?php
// Install WordPress, activate WooCommerce and create its tables on an empty database.
// Run three times: php woocommerce_install.php <wordpress> wp|activate|tables
$step = $argv[2];
if ($step === 'wp') {
    define('WP_INSTALLING', true);
}
require __DIR__ . '/woocommerce_boot.php';
require ABSPATH . 'wp-admin/includes/admin.php';
add_filter('pre_wp_mail', '__return_true');
if ($step === 'wp') {
    require ABSPATH . 'wp-admin/includes/upgrade.php';
    wp_install('Demo', 'demo', 'demo@example.com', false, '', wp_generate_password());
} elseif ($step === 'activate') {
    $error = activate_plugin('woocommerce/woocommerce.php');
    echo is_wp_error($error) ? $error->get_error_message() : "activated\n";
} else {
    wp_set_current_user(1);
    WC_Install::install();
    echo WC()->version, "\n";
}
