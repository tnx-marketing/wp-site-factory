<?php
/**
 * Plugin Name: Booty Center Studio Extensions
 * Description: Custom functionality for Booty Center. Edit in wp-site-factory/sites/bootycenter/wordpress/plugins/bootycenter-studio/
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
						'site'    => 'bootycenter',
						'status'  => 'ok',
						'source'  => 'design-studio',
					);
				},
			)
		);
	}
);
