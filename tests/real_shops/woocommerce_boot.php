<?php
// Boot WordPress + WooCommerce from the command line.
// Usage in every script: php <script>.php /path/to/wordpress [arguments]
error_reporting(E_ERROR);
$_SERVER += ['HTTP_HOST' => 'localhost', 'SERVER_NAME' => 'localhost'];
$_SERVER['REQUEST_URI'] = '/';
$_SERVER['REMOTE_ADDR'] = '127.0.0.1';
require rtrim($argv[1] ?? getenv('WP_ROOT') ?: '.', '/') . '/wp-load.php';
