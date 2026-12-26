<?php
// What the OpenCart 3 product page displays to an anonymous visitor, from OpenCart's own classes, as JSON.
// Copy to catalog/controller/extension/feed/priceblind_truth.php, then open
// index.php?route=extension/feed/priceblind_truth   (remove the file afterwards)
class ControllerExtensionFeedPriceblindTruth extends Controller {
	public function index() {
		$this->load->model('catalog/product');
		$code = $this->session->data['currency'];
		$rate = $this->currency->getValue($code);
		$out = array();
		foreach ($this->model_catalog_product->getProducts() as $p) {
			// Same rule as the product page: the special price if there is one, tax included.
			$amount = (float)$p['special'] ? $p['special'] : $p['price'];
			$value = $this->currency->format($this->tax->calculate($amount, $p['tax_class_id'], $this->config->get('config_tax')), $code, $rate, false);
			$out[] = array(
				'id' => (string)$p['product_id'],
				'title' => html_entity_decode($p['name'], ENT_QUOTES, 'UTF-8'),
				'price' => round((float)$value, 2),
				'currency' => $code,
				'quantity' => (int)$p['quantity'],
				'availability' => $p['quantity'] > 0 ? 'in_stock' : 'out_of_stock',
				'has_description' => trim($p['description']) !== ''
			);
		}
		usort($out, function ($a, $b) { return $a['id'] - $b['id']; });
		$this->response->addHeader('Content-Type: application/json');
		$this->response->setOutput(json_encode($out, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
	}
}
