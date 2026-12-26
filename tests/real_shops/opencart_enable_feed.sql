-- Enable OpenCart 3's built-in "Google Base" feed, as the admin "install" button and settings page would.
CREATE TABLE oc_google_base_category (
  google_base_category_id INT NOT NULL AUTO_INCREMENT, name VARCHAR(255) NOT NULL,
  PRIMARY KEY (google_base_category_id)) ENGINE=MyISAM DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
CREATE TABLE oc_google_base_category_to_category (
  google_base_category_id INT NOT NULL, category_id INT NOT NULL,
  PRIMARY KEY (google_base_category_id, category_id)) ENGINE=MyISAM DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO oc_extension (type, code) VALUES ('feed', 'google_base');
INSERT INTO oc_setting (store_id, code, `key`, value, serialized) VALUES (0, 'feed_google_base', 'feed_google_base_status', '1', 0);
-- The feed only contains products of categories that are mapped to a Google category.
INSERT INTO oc_google_base_category (google_base_category_id, name) VALUES (222, 'Electronics');
INSERT INTO oc_google_base_category_to_category SELECT DISTINCT 222, category_id FROM oc_product_to_category;
