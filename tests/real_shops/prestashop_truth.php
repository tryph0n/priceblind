<?php
// Dump what an anonymous visitor gets, computed by PrestaShop's own classes, as JSON.
// Only products that visitor can find in the catalogue are listed.
require __DIR__ . '/prestashop_boot.php';

$language = (int) Language::getIdByIso('fr');
$showPrices = Configuration::showPrices()
    && (!Configuration::get('PS_CATALOG_MODE') || Configuration::get('PS_CATALOG_MODE_WITH_PRICES'));

$out = [];
foreach (Db::getInstance()->executeS('SELECT id_product FROM ' . _DB_PREFIX_ . 'product ORDER BY id_product') as $row) {
    $id = (int) $row['id_product'];
    $product = new Product($id, false, $language);
    if (!$product->active || $product->visibility === 'none' || !Product::checkAccessStatic($id, 0)) {
        continue;
    }
    $category = new Category($product->id_category_default, $language);
    $quantity = StockAvailable::getQuantityAvailableByProduct($id, 0);
    if ($quantity > 0 || !Configuration::get('PS_STOCK_MANAGEMENT')) {
        $availability = 'in_stock';
    } elseif (Product::isAvailableWhenOutOfStock(StockAvailable::outOfStock($id))) {
        $availability = 'backorder';
    } else {
        $availability = 'out_of_stock';
    }
    // Every variant, priced by PrestaShop itself. A product without variants counts as one.
    $prices = $orderable = [];
    foreach (array_column(Product::getProductAttributesIds($id), 'id_product_attribute') ?: [null] as $variant) {
        $prices[] = $price = round(Product::getPriceStatic($id, true, $variant), 2);
        if (!Configuration::get('PS_STOCK_MANAGEMENT')
            || Product::isAvailableWhenOutOfStock(StockAvailable::outOfStock($id))
            || StockAvailable::getQuantityAvailableByProduct($id, $variant) > 0) {
            $orderable[] = $price;
        }
    }
    $showPrice = $showPrices && $product->show_price;
    $cover = Image::getCover($id);
    $out[] = [
        'id' => (string) $id,
        'title' => $product->name,
        'category' => $category->name,
        'price' => $showPrice ? min($orderable ?: $prices) : null,
        'price_is_from' => $showPrice && min($prices) < max($prices) ? 'yes' : '',
        'variants' => $prices,  // not compared, useful to understand a difference
        'availability' => $availability,
        'reference' => (string) $product->reference,
        'gtin' => (string) $product->ean13,
        'image' => $cover ? 'img/p/' . (new Image($cover['id_image']))->getExistingImgPath() . '.jpg' : '',
    ];
}
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT), "\n";
