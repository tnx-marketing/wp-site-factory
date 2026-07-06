<?php
/**
 * Plugin Name: Thai Nexus Studio Extensions
 * Description: Custom functionality for Thai Nexus. Edit in wp-site-factory/sites/thainexus/wordpress/plugins/thainexus-studio/
 * Version: 0.1.0
 * Author: Design Studio
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

add_action(
	'rest_api_init',
	static function () {
		register_rest_route(
			'thainexus/v1',
			'/studio-health',
			array(
				'methods'             => 'GET',
				'permission_callback' => static function () {
					return current_user_can( 'edit_posts' );
				},
				'callback'            => static function () {
					return array(
						'site'    => 'thainexus',
						'status'  => 'ok',
						'source'  => 'design-studio',
					);
				},
			)
		);
	}
);
