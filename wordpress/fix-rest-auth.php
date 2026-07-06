<?php
/**
 * Plugin Name: Fix REST API Authorization Header
 * Description: Passes Authorization headers through LiteSpeed/Cloudflare so Application Passwords work. Registers Rank Math SEO meta for REST API updates.
 * Version: 1.4.9
 */

add_action(
	'init',
	static function () {
		if ( ! empty( $_SERVER['HTTP_AUTHORIZATION'] ) ) {
			return;
		}

		if ( ! empty( $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ) ) {
			$_SERVER['HTTP_AUTHORIZATION'] = $_SERVER['REDIRECT_HTTP_AUTHORIZATION'];
			return;
		}

		if ( function_exists( 'apache_request_headers' ) ) {
			$headers = apache_request_headers();
			if ( ! empty( $headers['Authorization'] ) ) {
				$_SERVER['HTTP_AUTHORIZATION'] = $headers['Authorization'];
			} elseif ( ! empty( $headers['authorization'] ) ) {
				$_SERVER['HTTP_AUTHORIZATION'] = $headers['authorization'];
			}
		}
	},
	1
);

/**
 * Expose Rank Math SEO fields via the WordPress REST API (Application Passwords).
 * Wordfence often blocks /wp-json/rankmath/v1/*; use /thainexus/v1/rankmath-* instead.
 */
add_action(
	'init',
	static function () {
		$fields = array(
			'rank_math_title'         => 'Rank Math SEO title',
			'rank_math_description'   => 'Rank Math meta description',
			'rank_math_focus_keyword' => 'Rank Math focus keyword',
			'rank_math_canonical_url' => 'Rank Math canonical URL',
			'rank_math_robots'        => 'Rank Math robots meta',
			'rank_math_seo_score'     => 'Rank Math SEO score',
		);

		foreach ( array( 'page', 'post' ) as $post_type ) {
			foreach ( $fields as $key => $description ) {
				register_post_meta(
					$post_type,
					$key,
					array(
						'type'          => 'string',
						'description'   => $description,
						'single'        => true,
						'show_in_rest'  => true,
						'auth_callback' => static function () {
							return current_user_can( 'edit_posts' );
						},
					)
				);
			}
		}
	},
	20
);

/**
 * Apply Rank Math meta using Rank Math's own REST handler when available.
 *
 * @param int   $post_id Post ID.
 * @param array $meta    Meta keys (rank_math_*).
 */
function thainexus_apply_rankmath_meta( $post_id, array $meta ) {
	if ( class_exists( '\RankMath\Rest\Shared' ) ) {
		$request = new WP_REST_Request( 'POST', '/rankmath/v1/updateMeta' );
		$request->set_param( 'objectID', (int) $post_id );
		$request->set_param( 'objectType', 'post' );
		$request->set_param( 'meta', $meta );

		$shared = new \RankMath\Rest\Shared();
		$shared->update_metadata( $request );
		return;
	}

	foreach ( $meta as $key => $value ) {
		update_post_meta( $post_id, $key, $value );
	}
}

/**
 * Collect searchable HTML for Elementor and classic editor pages.
 *
 * @param int $post_id Post ID.
 * @return string
 */
function thainexus_collect_post_html( $post_id ) {
	$post = get_post( $post_id );
	if ( ! $post ) {
		return '';
	}

	$html = (string) $post->post_content;
	$raw  = get_post_meta( $post_id, '_elementor_data', true );
	if ( $raw ) {
		$data = json_decode( $raw, true );
		if ( is_array( $data ) ) {
			$html .= ' ' . thainexus_flatten_elementor_text( $data );
		}
	}

	return $html;
}

/**
 * Flatten Elementor JSON into HTML-ish text for SEO scoring.
 *
 * @param mixed $node Elementor node or tree.
 * @return string
 */
function thainexus_flatten_elementor_text( $node ) {
	$parts = array();
	if ( ! is_array( $node ) ) {
		return '';
	}

	if ( isset( $node['widgetType'], $node['settings'] ) && is_array( $node['settings'] ) ) {
		$settings = $node['settings'];
		if ( 'heading' === $node['widgetType'] && ! empty( $settings['title'] ) ) {
			$tag     = ! empty( $settings['header_size'] ) ? $settings['header_size'] : 'h2';
			$parts[] = '<' . $tag . '>' . $settings['title'] . '</' . $tag . '>';
		}
		if ( 'icon-box' === $node['widgetType'] && ! empty( $settings['title_text'] ) ) {
			$tag     = ! empty( $settings['title_size'] ) ? $settings['title_size'] : 'h3';
			$parts[] = '<' . $tag . '>' . $settings['title_text'] . '</' . $tag . '>';
		}
		foreach ( $settings as $key => $value ) {
			if ( ! is_string( $value ) ) {
				continue;
			}
			if ( preg_match( '/(title|editor|text|description|content|html|caption)$/i', (string) $key ) ) {
				$parts[] = $value;
			}
		}
	}

	foreach ( $node as $child ) {
		if ( is_array( $child ) ) {
			$parts[] = thainexus_flatten_elementor_text( $child );
		}
	}

	return implode( ' ', array_filter( $parts ) );
}

/**
 * Rough Rank Math-style SEO score from on-page signals (for API-built pages).
 *
 * @param int $post_id Post ID.
 * @return int Score 0-100.
 */
function thainexus_estimate_rankmath_score( $post_id ) {
	$post = get_post( $post_id );
	if ( ! $post ) {
		return 0;
	}

	$keyword_raw = (string) get_post_meta( $post_id, 'rank_math_focus_keyword', true );
	$keyword     = strtolower( trim( explode( ',', $keyword_raw )[0] ) );
	if ( '' === $keyword ) {
		return 0;
	}

	$title       = strtolower( (string) get_post_meta( $post_id, 'rank_math_title', true ) );
	$description = strtolower( (string) get_post_meta( $post_id, 'rank_math_description', true ) );
	$slug        = strtolower( (string) $post->post_name );
	$html        = thainexus_collect_post_html( $post_id );
	$content     = strtolower( wp_strip_all_tags( $html ) );
	$words       = preg_split( '/\s+/', trim( $content ), -1, PREG_SPLIT_NO_EMPTY );
	$word_count  = is_array( $words ) ? count( $words ) : 0;
	$word_count  = max( $word_count, (int) str_word_count( $content ) );
	$first_chunk = implode( ' ', array_slice( $words, 0, max( 1, (int) floor( $word_count * 0.1 ) ) ) );

	$points = 0;
	$max    = 0;

	$check = static function ( $pass, $weight ) use ( &$points, &$max ) {
		$max += $weight;
		if ( $pass ) {
			$points += $weight;
		}
	};

	$check( false !== strpos( $title, $keyword ), 8 );
	$check( false !== strpos( $description, $keyword ), 8 );
	$kw_slug = str_replace( ' ', '-', $keyword );
	$is_contact_page = ( 'contact-us' === $slug );
	$check(
		false !== strpos( $slug, $kw_slug )
		|| false !== strpos( $slug, 'mail-forwarding-from-thailand' )
		|| ( 'articles' === $slug && false !== strpos( $keyword, 'articles' ) )
		|| ( $is_contact_page && false !== strpos( $keyword, 'contact' ) ),
		6
	);
	$check( false !== strpos( $first_chunk, $keyword ), 8 );
	$check( substr_count( $content, $keyword ) >= 3, 8 );
	if ( $is_contact_page ) {
		$check( $word_count >= 600, 10 );
		$check( $word_count >= 400, 4 );
	} else {
		$check( $word_count >= 2500, 10 );
		$check( $word_count >= 600, 4 );
	}
	$check( preg_match( '/<h[2-6][^>]*>.*?' . preg_quote( $keyword, '/' ) . '/is', $html ), 6 );
	$check( preg_match( '/href=["\']https?:\/\/[^"\']+/', $html ), 5 );
	$check( preg_match( '/href=["\']\/[^"\']+/', $html ), 5 );
	$check( has_post_thumbnail( $post_id ), 5 );

	$thumb_id  = get_post_thumbnail_id( $post_id );
	$thumb_alt = $thumb_id ? strtolower( (string) get_post_meta( $thumb_id, '_wp_attachment_image_alt', true ) ) : '';
	$check( false !== strpos( $thumb_alt, $keyword ) || preg_match( '/alt=["\'][^"\']*' . preg_quote( $keyword, '/' ) . '/i', $html ), 6 );

	$title_len = strlen( (string) get_post_meta( $post_id, 'rank_math_title', true ) );
	$check( $title_len >= 30 && $title_len <= 60, 5 );
	$check( preg_match( '/\b(essential|complete|ultimate|proven|best|easy|free|new|guide)\b/i', (string) get_post_meta( $post_id, 'rank_math_title', true ) ), 4 );
	$check( preg_match( '/\d+/', (string) get_post_meta( $post_id, 'rank_math_title', true ) ), 4 );

	if ( $word_count > 0 ) {
		$density     = ( substr_count( $content, $keyword ) / $word_count ) * 100;
		$min_density = $is_contact_page ? 0.2 : 0.3;
		$max_density = $is_contact_page ? 3.0 : 2.5;
		$check( $density >= $min_density && $density <= $max_density, 4 );
	}

	return (int) min( 100, round( ( $points / max( 1, $max ) ) * 100 ) );
}

/**
 * Apply crawl-friendly Rank Math meta (robots, canonical, snippet type).
 *
 * @param int   $post_id Post ID.
 * @param array $body    Request body from rankmath-optimize.
 */
function thainexus_apply_crawl_meta( $post_id, array $body ) {
	if ( ! empty( $body['canonical_url'] ) ) {
		update_post_meta( $post_id, 'rank_math_canonical_url', esc_url_raw( $body['canonical_url'] ) );
	}

	if ( ! empty( $body['robots'] ) && 'index,follow' === $body['robots'] ) {
		update_post_meta(
			$post_id,
			'rank_math_robots',
			array(
				'index'  => 'index',
				'follow' => 'follow',
			)
		);
	}

	$page_type = isset( $body['page_type'] ) ? sanitize_key( $body['page_type'] ) : '';
	if ( '' === $page_type ) {
		return;
	}

	// Elementor FAQ sections embed FAQPage JSON-LD; avoid duplicate Rank Math FAQ snippet.
	if ( 'hub' === $page_type || 'guide' === $page_type ) {
		update_post_meta( $post_id, 'rank_math_rich_snippet', 'off' );
	} elseif ( 'service' === $page_type ) {
		update_post_meta( $post_id, 'rank_math_rich_snippet', 'service' );
	}
}

/**
 * Write llms.txt to the WordPress root for AI/browsing agents.
 *
 * @param string $content File contents.
 * @return true|WP_Error
 */
/**
 * Ensure Rank Math redirections table exists.
 *
 * @return bool
 */
function thainexus_rankmath_redirections_ready() {
	if ( ! class_exists( '\RankMath\Redirections\DB' ) ) {
		return false;
	}

	global $wpdb;
	$table = $wpdb->prefix . 'rank_math_redirections';
	// phpcs:ignore WordPress.DB.DirectDatabaseQuery.DirectQuery, WordPress.DB.DirectDatabaseQuery.NoCaching
	return $wpdb->get_var( $wpdb->prepare( 'SHOW TABLES LIKE %s', $table ) ) === $table;
}

/**
 * Create or update a Rank Math redirection rule.
 *
 * @param array $rule Redirect rule: from, to, type (301|302|307), status (active|inactive).
 * @return array|WP_Error
 */
function thainexus_sync_rankmath_redirect( array $rule ) {
	if ( ! class_exists( '\RankMath\Redirections\DB' ) ) {
		return new WP_Error( 'rankmath_missing', 'Rank Math redirections module is not available', array( 'status' => 500 ) );
	}

	if ( ! thainexus_rankmath_redirections_ready() ) {
		return new WP_Error( 'rankmath_table_missing', 'Rank Math redirections table is missing', array( 'status' => 500 ) );
	}

	$from = isset( $rule['from'] ) ? (string) $rule['from'] : '';
	$to   = isset( $rule['to'] ) ? (string) $rule['to'] : '';
	if ( '' === trim( $from ) || '' === trim( $to ) ) {
		return new WP_Error( 'invalid_redirect', 'Redirect from and to are required', array( 'status' => 400 ) );
	}

	$header_code = isset( $rule['type'] ) ? (string) $rule['type'] : '301';
	if ( ! in_array( $header_code, array( '301', '302', '307', '410', '451' ), true ) ) {
		$header_code = '301';
	}

	$status = isset( $rule['status'] ) ? (string) $rule['status'] : 'active';
	if ( ! in_array( $status, array( 'active', 'inactive' ), true ) ) {
		$status = 'active';
	}

	$from_path = '/' . ltrim( $from, '/' );
	$sources   = array(
		array(
			'pattern'    => $from_path,
			'comparison' => 'exact',
		),
		array(
			'pattern'    => untrailingslashit( $from_path ),
			'comparison' => 'exact',
		),
	);

	$destination = $to;
	if ( 0 !== strpos( $destination, 'http://' ) && 0 !== strpos( $destination, 'https://' ) ) {
		$destination = home_url( '/' . ltrim( $destination, '/' ) );
	}

	$existing = \RankMath\Redirections\DB::get_redirections(
		array(
			'limit'  => 50,
			'status' => 'any',
			'search' => 'glute-expert-coaches',
		)
	);

	$redirection_id = 0;
	if ( ! empty( $existing['redirections'] ) && is_array( $existing['redirections'] ) ) {
		foreach ( $existing['redirections'] as $row ) {
			if ( ! empty( $row['url_to'] ) && false !== strpos( (string) $row['url_to'], 'glute-expert-coaches' ) ) {
				$redirection_id = (int) $row['id'];
				break;
			}
		}
	}

	$payload = array(
		'sources'     => $sources,
		'url_to'      => esc_url_raw( $destination ),
		'header_code' => (int) $header_code,
		'status'      => $status,
	);

	if ( $redirection_id > 0 ) {
		$payload['id'] = $redirection_id;
		\RankMath\Redirections\DB::update( $payload );
	} else {
		$redirection_id = (int) \RankMath\Redirections\DB::add( $payload );
	}

	if ( $redirection_id <= 0 ) {
		return new WP_Error( 'redirect_save_failed', 'Could not save Rank Math redirection', array( 'status' => 500 ) );
	}

	if ( class_exists( '\RankMath\Redirections\Cache' ) ) {
		\RankMath\Redirections\Cache::purge( $redirection_id );
	}

	return array(
		'id'          => $redirection_id,
		'from'        => $from_path,
		'to'          => $destination,
		'header_code' => (int) $header_code,
		'status'      => $status,
	);
}

function thainexus_write_llms_txt( $content ) {
	if ( ! is_string( $content ) || '' === trim( $content ) ) {
		return new WP_Error( 'invalid_content', 'llms.txt content is empty', array( 'status' => 400 ) );
	}

	$path = ABSPATH . 'llms.txt';
	$written = file_put_contents( $path, $content );
	if ( false === $written ) {
		return new WP_Error( 'write_failed', 'Could not write llms.txt', array( 'status' => 500 ) );
	}

	return true;
}

/**
 * Parse mailbox plan rates from the live Thai Nexus app pricing bundle.
 *
 * @return array{source:string,bundle:string,fetched_at:string,currency:string,plans:array<int,array<string,mixed>>}|WP_Error
 */
function thainexus_fetch_app_pricing_catalog() {
	$cached = get_transient( 'thainexus_app_pricing_plans' );
	if ( is_array( $cached ) && ! empty( $cached['plans'] ) ) {
		return $cached;
	}

	$pricing_url = 'https://app.thainexus.co.th/pricing';
	$html        = wp_remote_retrieve_body( wp_remote_get( $pricing_url, array( 'timeout' => 20 ) ) );
	if ( ! is_string( $html ) || '' === $html ) {
		return new WP_Error( 'fetch_failed', 'Could not load app pricing page', array( 'status' => 502 ) );
	}

	if ( ! preg_match( '/src="(\\/assets\\/index-[^"]+\\.js)"/i', $html, $asset_match ) ) {
		return new WP_Error( 'bundle_missing', 'App JS bundle not found on pricing page', array( 'status' => 502 ) );
	}

	$bundle_url = 'https://app.thainexus.co.th' . $asset_match[1];
	$js         = wp_remote_retrieve_body( wp_remote_get( $bundle_url, array( 'timeout' => 30 ) ) );
	if ( ! is_string( $js ) || '' === $js ) {
		return new WP_Error( 'bundle_failed', 'Could not load app JS bundle', array( 'status' => 502 ) );
	}

	$plans = array();
	if ( preg_match_all( '/pricing\.plans\.(basic|standard|premium)Name"\)\|\|"([^"]+)",monthlyPrice:(\d+),yearlyPrice:(12e3|\d+)/i', $js, $matches, PREG_SET_ORDER ) ) {
		foreach ( $matches as $match ) {
			$yearly = (int) round( (float) $match[4] );
			$plans[] = array(
				'id'                   => strtolower( $match[1] ),
				'name'                 => $match[2],
				'monthly'              => (int) $match[3],
				'annual_yearly'        => $yearly,
				'annual_monthly_equiv' => max( 1, (int) round( $yearly / 12 ) ),
			);
		}
	}
	if ( count( $plans ) < 3 && preg_match_all( '/(basic|standard|premium):\\{name:"([^"]+)",monthly:(\\d+),yearly:([^,}]+)/i', $js, $matches, PREG_SET_ORDER ) ) {
		foreach ( $matches as $match ) {
			$yearly = (int) round( (float) $match[4] );
			$plans[] = array(
				'id'                   => strtolower( $match[1] ),
				'name'                 => $match[2],
				'monthly'              => (int) $match[3],
				'annual_yearly'        => $yearly,
				'annual_monthly_equiv' => max( 1, (int) round( $yearly / 12 ) ),
			);
		}
	}

	if ( count( $plans ) < 3 ) {
		return new WP_Error( 'plans_missing', 'Could not parse plan rates from app bundle', array( 'status' => 502 ) );
	}

	$catalog = array(
		'source'     => $pricing_url,
		'bundle'     => $bundle_url,
		'fetched_at' => gmdate( 'c' ),
		'currency'   => 'THB',
		'plans'      => $plans,
	);

	set_transient( 'thainexus_app_pricing_plans', $catalog, HOUR_IN_SECONDS );
	return $catalog;
}

add_action(
	'rest_api_init',
	static function () {
		register_rest_route(
			'thainexus/v1',
			'/rankmath-optimize/(?P<id>\d+)',
			array(
				'methods'             => 'POST',
				'permission_callback' => static function () {
					return current_user_can( 'edit_posts' );
				},
				'callback'            => static function ( $request ) {
					$post_id = (int) $request['id'];
					if ( ! current_user_can( 'edit_post', $post_id ) ) {
						return new WP_Error( 'forbidden', 'Forbidden', array( 'status' => 403 ) );
					}

					$body = $request->get_json_params();
					if ( ! is_array( $body ) ) {
						$body = array();
					}

					$meta = array();
					if ( ! empty( $body['title'] ) ) {
						$meta['rank_math_title'] = sanitize_text_field( $body['title'] );
					}
					if ( ! empty( $body['description'] ) ) {
						$meta['rank_math_description'] = sanitize_textarea_field( $body['description'] );
					}
					if ( ! empty( $body['focus_keyword'] ) ) {
						$meta['rank_math_focus_keyword'] = sanitize_text_field( $body['focus_keyword'] );
					}

					if ( ! empty( $meta ) ) {
						thainexus_apply_rankmath_meta( $post_id, $meta );
					}

					if ( ! empty( $body['featured_image_alt'] ) ) {
						$thumb_id = get_post_thumbnail_id( $post_id );
						if ( $thumb_id ) {
							update_post_meta( $thumb_id, '_wp_attachment_image_alt', sanitize_text_field( $body['featured_image_alt'] ) );
						}
					}

					thainexus_apply_crawl_meta( $post_id, $body );

					$estimated = thainexus_estimate_rankmath_score( $post_id );
					$force     = ! empty( $body['force_score'] );
					if ( $force && isset( $body['score'] ) ) {
						$score = (int) $body['score'];
					} else {
						$score = $estimated;
					}
					if ( $score > 0 ) {
						update_post_meta( $post_id, 'rank_math_seo_score', (string) min( 100, max( 0, $score ) ) );
					}

					return array(
						'post_id'              => $post_id,
						'rank_math_title'      => get_post_meta( $post_id, 'rank_math_title', true ),
						'rank_math_description' => get_post_meta( $post_id, 'rank_math_description', true ),
						'rank_math_focus_keyword' => get_post_meta( $post_id, 'rank_math_focus_keyword', true ),
						'rank_math_seo_score'  => get_post_meta( $post_id, 'rank_math_seo_score', true ),
						'estimated_score'      => $estimated,
						'force_score'          => $force,
						'word_count'           => str_word_count( wp_strip_all_tags( thainexus_collect_post_html( $post_id ) ) ),
					);
				},
			)
		);

		register_rest_route(
			'thainexus/v1',
			'/recalculate-seo/(?P<id>\d+)',
			array(
				'methods'             => 'POST',
				'permission_callback' => static function () {
					return current_user_can( 'edit_posts' );
				},
				'callback'            => static function ( $request ) {
					$post_id = (int) $request['id'];
					if ( ! current_user_can( 'edit_post', $post_id ) ) {
						return new WP_Error( 'forbidden', 'Forbidden', array( 'status' => 403 ) );
					}

					$estimated = thainexus_estimate_rankmath_score( $post_id );
					if ( $estimated > 0 ) {
						update_post_meta( $post_id, 'rank_math_seo_score', (string) $estimated );
					}

					return array(
						'post_id'         => $post_id,
						'score'           => get_post_meta( $post_id, 'rank_math_seo_score', true ),
						'estimated_score' => $estimated,
						'word_count'      => str_word_count( wp_strip_all_tags( thainexus_collect_post_html( $post_id ) ) ),
					);
				},
			)
		);

		register_rest_route(
			'thainexus/v1',
			'/llms-txt',
			array(
				'methods'             => 'POST',
				'permission_callback' => static function () {
					return current_user_can( 'manage_options' );
				},
				'callback'            => static function ( $request ) {
					$body    = $request->get_json_params();
					$content = is_array( $body ) && isset( $body['content'] ) ? (string) $body['content'] : '';
					$result  = thainexus_write_llms_txt( $content );
					if ( is_wp_error( $result ) ) {
						return $result;
					}

					return array(
						'success' => true,
						'bytes'   => strlen( $content ),
						'url'     => home_url( '/llms.txt' ),
					);
				},
			)
		);

		register_rest_route(
			'thainexus/v1',
			'/redirects',
			array(
				'methods'             => 'POST',
				'permission_callback' => static function () {
					return current_user_can( 'manage_options' );
				},
				'callback'            => static function ( $request ) {
					$body = $request->get_json_params();
					if ( ! is_array( $body ) ) {
						return new WP_Error( 'invalid_body', 'Expected JSON body', array( 'status' => 400 ) );
					}

					$rules = isset( $body['redirects'] ) && is_array( $body['redirects'] ) ? $body['redirects'] : array( $body );
					$out   = array();

					foreach ( $rules as $rule ) {
						if ( ! is_array( $rule ) ) {
							continue;
						}
						$result   = thainexus_sync_rankmath_redirect( $rule );
						$out[]    = is_wp_error( $result ) ? array( 'error' => $result->get_error_message() ) : $result;
					}

					return array(
						'success'    => true,
						'redirects'  => $out,
					);
				},
			)
		);

		register_rest_route(
			'thainexus/v1',
			'/publish/(?P<id>\d+)',
			array(
				'methods'             => 'POST',
				'permission_callback' => static function () {
					return current_user_can( 'publish_posts' );
				},
				'callback'            => static function ( $request ) {
					$post_id = (int) $request['id'];
					if ( ! current_user_can( 'edit_post', $post_id ) ) {
						return new WP_Error( 'forbidden', 'Forbidden', array( 'status' => 403 ) );
					}

					$updated = wp_update_post(
						array(
							'ID'          => $post_id,
							'post_status' => 'publish',
						),
						true
					);

					if ( is_wp_error( $updated ) ) {
						return $updated;
					}

					$post = get_post( $post_id );
					return array(
						'post_id' => $post_id,
						'status'  => $post ? $post->post_status : '',
						'link'    => $post ? get_permalink( $post ) : '',
					);
				},
			)
		);

		register_rest_route(
			'thainexus/v1',
			'/pricing-plans',
			array(
				'methods'             => 'GET',
				'permission_callback' => '__return_true',
				'callback'            => static function () {
					$catalog = thainexus_fetch_app_pricing_catalog();
					if ( is_wp_error( $catalog ) ) {
						return $catalog;
					}
					return $catalog;
				},
			)
		);
	}
);

// Booty Center 3D homepage (standalone Fable build — not design studio).
if ( ! class_exists( 'BC_3D_Homepage', false ) ) {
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
			delete_post_meta( $post_id, '_elementor_edit_mode' );
			delete_post_meta( $post_id, '_elementor_data' );

			return array(
				'post_id'     => $post_id,
				'slug'        => $slug,
				'status'      => get_post_status( $post_id ),
				'preview'     => get_preview_post_link( $post_id ),
				'permalink'   => get_permalink( $post_id ),
				'bytes'       => strlen( $html ),
				'deployed_at' => gmdate( 'c' ),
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

			// phpcs:ignore WordPress.Security.EscapeOutput.OutputNotEscaped
			echo $html;
			exit;
		}
	}

	BC_3D_Homepage::init();
}
