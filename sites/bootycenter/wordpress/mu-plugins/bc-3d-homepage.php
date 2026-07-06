<?php
/**
 * Plugin Name: Booty Center 3D Homepage
 * Description: Renders standalone Fable-built 3D scroll homepages outside Elementor. Not part of the design studio.
 * Version: 1.0.0
 * Author: Booty Center
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

/**
 * Booty Center 3D homepage renderer and REST deploy (no Elementor).
 */
final class BC_3D_Homepage {

	const META_ENABLED  = 'bc_3d_enabled';
	const META_DOCUMENT = 'bc_3d_document_html';
	const META_VERSION  = 'bc_3d_asset_version';

	public static function init(): void {
		add_action( 'rest_api_init', array( __CLASS__, 'register_routes' ) );
		add_action( 'template_redirect', array( __CLASS__, 'maybe_render' ), 0 );
	}

	public static function register_routes(): void {
		register_rest_route(
			'thainexus/v1',
			'/bootycenter-3d-homepage/health',
			array(
				'methods'             => 'GET',
				'permission_callback' => static function () {
					return current_user_can( 'edit_posts' );
				},
				'callback'            => static function () {
					return array(
						'ok'     => true,
						'source' => 'bootycenter-3d-homepage',
						'note'   => 'Standalone 3D renderer. Not design studio.',
					);
				},
			)
		);

		register_rest_route(
			'thainexus/v1',
			'/bootycenter-3d-homepage/deploy',
			array(
				'methods'             => 'POST',
				'permission_callback' => static function () {
					return current_user_can( 'edit_posts' );
				},
				'callback'            => array( __CLASS__, 'rest_deploy' ),
			)
		);
	}

	/**
	 * @param WP_REST_Request $request Request.
	 * @return array|WP_Error
	 */
	public static function rest_deploy( WP_REST_Request $request ) {
		$body = $request->get_json_params();
		if ( ! is_array( $body ) ) {
			return new WP_Error( 'invalid_body', 'Expected JSON body', array( 'status' => 400 ) );
		}

		$slug   = sanitize_title( (string) ( $body['slug'] ?? 'home-3d-fable' ) );
		$title  = sanitize_text_field( (string) ( $body['title'] ?? 'Booty Center 3D Homepage (Fable Draft)' ) );
		$status = in_array( $body['status'] ?? 'draft', array( 'draft', 'publish', 'private' ), true )
			? (string) $body['status']
			: 'draft';
		$html   = (string) ( $body['document_html'] ?? '' );

		if ( $slug === '' || $html === '' ) {
			return new WP_Error( 'missing_fields', 'slug and document_html are required', array( 'status' => 400 ) );
		}

		$existing = get_posts(
			array(
				'name'           => $slug,
				'post_type'      => 'page',
				'post_status'    => array( 'draft', 'publish', 'private', 'pending' ),
				'posts_per_page' => 1,
				'fields'         => 'ids',
			)
		);

		$post_id = $existing ? (int) $existing[0] : 0;
		$args    = array(
			'post_title'   => $title,
			'post_name'    => $slug,
			'post_type'    => 'page',
			'post_status'  => $status,
			'post_content' => '<!-- Booty Center 3D homepage. Content served by bc_3d_document_html meta. -->',
		);

		if ( $post_id > 0 ) {
			$args['ID'] = $post_id;
			$result     = wp_update_post( $args, true );
		} else {
			$result = wp_insert_post( $args, true );
		}

		if ( is_wp_error( $result ) ) {
			return $result;
		}

		$post_id = (int) $result;
		update_post_meta( $post_id, self::META_ENABLED, '1' );
		update_post_meta( $post_id, self::META_DOCUMENT, $html );
		update_post_meta( $post_id, self::META_VERSION, gmdate( 'c' ) );
		update_post_meta( $post_id, '_wp_page_template', 'elementor_canvas' );

		// Keep Elementor from hijacking the front-end.
		delete_post_meta( $post_id, '_elementor_edit_mode' );
		delete_post_meta( $post_id, '_elementor_data' );

		return array(
			'post_id'    => $post_id,
			'slug'       => $slug,
			'status'     => get_post_status( $post_id ),
			'preview'    => get_preview_post_link( $post_id ),
			'permalink'  => get_permalink( $post_id ),
			'bytes'      => strlen( $html ),
			'deployed_at'=> gmdate( 'c' ),
		);
	}

	public static function maybe_render(): void {
		if ( ! is_singular( 'page' ) ) {
			return;
		}

		$post_id = (int) get_queried_object_id();
		if ( get_post_meta( $post_id, self::META_ENABLED, true ) !== '1' ) {
			return;
		}

		$html = (string) get_post_meta( $post_id, self::META_DOCUMENT, true );
		if ( $html === '' ) {
			return;
		}

		if ( ! headers_sent() ) {
			header( 'Content-Type: text/html; charset=utf-8' );
			header( 'X-BootyCenter-3D: 1' );
		}

		// phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped -- trusted deploy HTML from authenticated REST.
		echo $html;
		exit;
	}
}

BC_3D_Homepage::init();
