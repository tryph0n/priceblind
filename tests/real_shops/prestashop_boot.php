<?php
// Boot PrestaShop from the command line, as an anonymous visitor of the front office.
// Usage in every script: php <script>.php /path/to/prestashop
error_reporting(E_ERROR);
$root = rtrim($argv[1] ?? getenv('PS_ROOT') ?: '.', '/');
$_SERVER['HTTP_HOST'] = 'localhost';
$_SERVER['REQUEST_URI'] = '/';
$_SERVER['REMOTE_ADDR'] = '127.0.0.1';
define('_PS_ADMIN_DIR_', $root . '/admin-dev');
require $root . '/config/config.inc.php';
