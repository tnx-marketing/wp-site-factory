/* ============================================================================
   Booty Center - Cinematic 3D Scroll Homepage
   home-3d.js
   Tiers: 2 = full 3D scrub, 1 = static composed frame, 0 = HTML only
   ==========================================================================*/
(function () {
  'use strict';

  /* --------------------------------------------------------------------- */
  /* Analytics                                                              */
  /* --------------------------------------------------------------------- */
  window.dataLayer = window.dataLayer || [];

  var bcAnalytics = {
    _fired: {},
    push: function (event, params) {
      var payload = Object.assign({ event: event }, params || {});
      window.dataLayer.push(payload);
    },
    once: function (key, event, params) {
      if (this._fired[key]) return;
      this._fired[key] = true;
      this.push(event, params);
    }
  };
  window.bcAnalytics = bcAnalytics;

  /* --------------------------------------------------------------------- */
  /* Tier detection                                                         */
  /* --------------------------------------------------------------------- */
  function detectTier() {
    try {
      if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return 0;
      var c = document.createElement('canvas');
      var gl = c.getContext('webgl2') || c.getContext('webgl') || c.getContext('experimental-webgl');
      if (!gl) return 0;

      var weak = false;
      var dbg = gl.getExtension('WEBGL_debug_renderer_info');
      if (dbg) {
        var renderer = String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || '').toLowerCase();
        if (/swiftshader|llvmpipe|software|microsoft basic/.test(renderer)) weak = true;
      }
      var cores = navigator.hardwareConcurrency || 4;
      if (cores <= 2) weak = true;
      var mem = navigator.deviceMemory;
      if (mem && mem <= 2) weak = true;
      var small = Math.min(window.innerWidth, window.innerHeight) < 420;
      if (small && (window.devicePixelRatio || 1) >= 3 && cores <= 4) weak = true;

      var lose = gl.getExtension('WEBGL_lose_context');
      if (lose) lose.loseContext();
      return weak ? 1 : 2;
    } catch (e) {
      return 0;
    }
  }

  var TIER = detectTier();
  var IS_MOBILE = Math.min(window.innerWidth, window.innerHeight) < 768 ||
    /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);

  document.body.classList.add('bc-tier-' + TIER);
  if (IS_MOBILE) document.body.classList.add('bc-mobile');
  bcAnalytics.push('bc_experience_tier', { tier: TIER, mobile: IS_MOBILE });

  /* --------------------------------------------------------------------- */
  /* Constants                                                              */
  /* --------------------------------------------------------------------- */
  var PINK = 0xFF0080;
  var SECTION_IDS = ['hero', 'pain', 'imagine', 'transformations', 'results',
    'blueprint', 'pricing', 'value', 'tools', 'method', 'coaches', 'faq'];

  var TRANSFORMATION_IMAGES = [
    'https://media.base44.com/images/public/user_68f7b3527ddb18925700504b/fdde9d611_transform-1.png',
    'https://media.bootycenter.com/wp-content/uploads/2026/03/Side-View-Body-Transformation-Comparison-new.webp',
    'https://media.base44.com/images/public/user_68f7b3527ddb18925700504b/98dbd6d09_transform-3.png',
    'https://media.bootycenter.com/wp-content/uploads/2026/03/Side-View-Body-Transformation-Comparison-in-Bikini.webp',
    'https://media.base44.com/images/public/user_68f7b3527ddb18925700504b/7c1bde9ac_transform-5.png',
    'https://media.bootycenter.com/wp-content/uploads/2026/03/Front-View-Bikini-Transformation-Comparison.webp',
    'https://media.base44.com/images/public/user_68f7b3527ddb18925700504b/289ef18f0_transform-7.png',
    'https://media.bootycenter.com/wp-content/uploads/2026/03/Back-View-Lower-Body-Transformation-Comparison-booty.webp'
  ];

  /* --------------------------------------------------------------------- */
  /* Lenis + GSAP setup (tier 2 only for Lenis)                             */
  /* --------------------------------------------------------------------- */
  var lenis = null;
  var gsapReady = typeof window.gsap !== 'undefined' && typeof window.ScrollTrigger !== 'undefined';

  if (gsapReady) {
    gsap.registerPlugin(ScrollTrigger);
  }

  if (TIER === 2 && typeof window.Lenis !== 'undefined' && gsapReady) {
    lenis = new Lenis({
      duration: 1.1,
      smoothWheel: true,
      smoothTouch: false
    });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(function (time) { lenis.raf(time * 1000); });
    gsap.ticker.lagSmoothing(0);
  }

  /* --------------------------------------------------------------------- */
  /* Section reach + scroll depth tracking                                  */
  /* --------------------------------------------------------------------- */
  (function trackSections() {
    if (!('IntersectionObserver' in window)) return;
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          var id = e.target.id || e.target.getAttribute('data-section') || 'unknown';
          bcAnalytics.once('sec_' + id, 'bc_section_view', { section: id });
          if (id === 'pricing') bcAnalytics.once('view_pricing', 'view_pricing', { section: 'pricing' });
          if (id === 'faq' && world) world.requestDestroy();
        }
      });
    }, { rootMargin: '-45% 0px -45% 0px' });
    document.querySelectorAll('section[data-section]').forEach(function (s) { obs.observe(s); });
  })();

  (function trackDepth() {
    var marks = [25, 50, 75, 100];
    function onScroll() {
      var doc = document.documentElement;
      var max = doc.scrollHeight - window.innerHeight;
      if (max <= 0) return;
      var pct = (window.scrollY / max) * 100;
      marks = marks.filter(function (m) {
        if (pct >= m) {
          bcAnalytics.once('depth_' + m, 'bc_scroll_depth', { depth: m });
          return false;
        }
        return true;
      });
      if (!marks.length) window.removeEventListener('scroll', onScroll);
    }
    window.addEventListener('scroll', onScroll, { passive: true });
  })();

  /* --------------------------------------------------------------------- */
  /* CTA click analytics                                                    */
  /* --------------------------------------------------------------------- */
  document.addEventListener('click', function (ev) {
    var a = ev.target.closest ? ev.target.closest('a, button') : null;
    if (!a) return;
    var href = a.getAttribute('href') || '';
    var label = (a.getAttribute('data-cta') || a.textContent || '').trim().slice(0, 80);

    if (a.hasAttribute('data-cta') || /btn|cta/i.test(a.className)) {
      bcAnalytics.push('bc_cta_click', { cta_label: label, cta_destination: href });
    }
    if (a.closest('#hero') && a.hasAttribute('data-cta')) {
      bcAnalytics.push('hero_cta_click', { cta_label: label });
    }
    if (href.indexOf('wa.me') !== -1) {
      bcAnalytics.push('whatsapp_click', { cta_destination: href });
    }
    if (href.indexOf('glutes-boost-starter') !== -1) {
      bcAnalytics.push('select_program_6w', { program: 'kickstarter' });
    }
    if (href.indexOf('ultimate-glutes-pro-12') !== -1) {
      bcAnalytics.push('select_program_12w', { program: 'success_path' });
    }
    if (href.indexOf('app.bootycenter.com/scanner') !== -1) bcAnalytics.push('ai_tool_click_scanner', {});
    if (href.indexOf('app.bootycenter.com/meals') !== -1) bcAnalytics.push('ai_tool_click_meals', {});
    if (href.indexOf('app.bootycenter.com/lab-results') !== -1) bcAnalytics.push('ai_tool_click_lab', {});
  });

  /* --------------------------------------------------------------------- */
  /* FAQ accordion analytics                                                */
  /* --------------------------------------------------------------------- */
  document.querySelectorAll('#faq details').forEach(function (d, i) {
    d.addEventListener('toggle', function () {
      if (d.open) {
        var q = d.querySelector('summary');
        bcAnalytics.push('faq_open', { question: q ? q.textContent.trim().slice(0, 100) : 'faq_' + i });
      }
    });
  });

  /* --------------------------------------------------------------------- */
  /* Currency toggle                                                        */
  /* --------------------------------------------------------------------- */
  (function currency() {
    var current = 'USD';
    function apply(cur) {
      current = cur;
      document.querySelectorAll('[data-usd]').forEach(function (n) {
        var v = n.getAttribute(cur === 'USD' ? 'data-usd' : 'data-eur');
        if (v != null) n.textContent = v;
      });
      document.querySelectorAll('[data-currency-pill]').forEach(function (p) {
        var active = p.getAttribute('data-currency-pill') === cur;
        p.classList.toggle('is-active', active);
        p.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
    }
    document.querySelectorAll('[data-currency-pill]').forEach(function (p) {
      p.addEventListener('click', function () {
        var cur = p.getAttribute('data-currency-pill');
        if (cur === current) return;
        apply(cur);
        bcAnalytics.push('bc_currency_toggle', { currency: cur });
      });
    });
    apply('USD');
  })();

  /* --------------------------------------------------------------------- */
  /* Scarcity month                                                         */
  /* --------------------------------------------------------------------- */
  (function scarcity() {
    var months = ['January', 'February', 'March', 'April', 'May', 'June',
      'July', 'August', 'September', 'October', 'November', 'December'];
    var now = new Date();
    var idx = now.getMonth();
    if (now.getDate() > 20) idx = (idx + 1) % 12;
    var month = months[idx];
    document.querySelectorAll('[data-scarcity]').forEach(function (n) {
      n.textContent = 'Only 12 spots left for ' + month + ' intake.';
    });
  })();

  /* --------------------------------------------------------------------- */
  /* Blueprint modal + exit intent                                          */
  /* --------------------------------------------------------------------- */
  (function blueprintModal() {
    var modal = document.getElementById('bc-blueprint-modal');
    if (!modal) return;
    var form = modal.querySelector('form');
    var success = modal.querySelector('[data-blueprint-success]');
    var lastFocus = null;
    var exitFired = false;

    function open(source) {
      lastFocus = document.activeElement;
      modal.hidden = false;
      modal.setAttribute('aria-hidden', 'false');
      document.body.classList.add('bc-modal-open');
      var first = modal.querySelector('input, button');
      if (first) first.focus();
      bcAnalytics.push('bc_blueprint_form', { action: 'open', source: source });
      bcAnalytics.push('blueprint_popup_open', { source: source });
    }
    function close() {
      modal.hidden = true;
      modal.setAttribute('aria-hidden', 'true');
      document.body.classList.remove('bc-modal-open');
      bcAnalytics.push('bc_blueprint_form', { action: 'close' });
      if (lastFocus && lastFocus.focus) lastFocus.focus();
    }

    document.querySelectorAll('[data-open-blueprint]').forEach(function (btn) {
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        open(btn.getAttribute('data-open-blueprint') || 'cta');
      });
    });
    modal.querySelectorAll('[data-close-blueprint]').forEach(function (btn) {
      btn.addEventListener('click', close);
    });
    modal.addEventListener('click', function (e) {
      if (e.target === modal) close();
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !modal.hidden) close();
    });

    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        form.hidden = true;
        if (success) success.hidden = false;
        bcAnalytics.push('bc_blueprint_form', { action: 'submit' });
        bcAnalytics.push('blueprint_lead', {});
        bcAnalytics.push('generate_lead', { lead_source: 'blueprint_modal' });
      });
    }

    // Desktop exit intent, once per visit
    if (!IS_MOBILE) {
      document.addEventListener('mouseout', function (e) {
        if (exitFired) return;
        if (e.relatedTarget || e.toElement) return;
        if (e.clientY > 10) return;
        exitFired = true;
        bcAnalytics.push('bc_exit_intent', {});
        if (modal.hidden) open('exit_intent');
      });
    }
  })();

  /* --------------------------------------------------------------------- */
  /* Idle CTA pulse: sections 4, 6, 11 once after 5s of no scroll           */
  /* --------------------------------------------------------------------- */
  (function idlePulse() {
    var targets = ['transformations', 'blueprint', 'coaches'];
    var pulsed = {};
    var timer = null;

    function armTimer() {
      if (timer) clearTimeout(timer);
      timer = setTimeout(function () {
        var vh = window.innerHeight;
        targets.forEach(function (id) {
          if (pulsed[id]) return;
          var sec = document.getElementById(id);
          if (!sec) return;
          var r = sec.getBoundingClientRect();
          if (r.top < vh * 0.6 && r.bottom > vh * 0.4) {
            var cta = sec.querySelector('a[data-cta], button[data-cta], a.bc-btn, button.bc-btn');
            if (cta) {
              pulsed[id] = true;
              cta.classList.add('bc-cta-pulse');
              setTimeout(function () { cta.classList.remove('bc-cta-pulse'); }, 2600);
            }
          }
        });
      }, 5000);
    }
    window.addEventListener('scroll', armTimer, { passive: true });
    armTimer();
  })();

  /* ======================================================================
     WEBGL WORLD (Tier 1 and 2)
     ====================================================================== */
  var world = null;

  function World() {
    var THREE = window.THREE;
    var canvas = document.getElementById('bc-world');
    if (!THREE || !canvas) return null;

    var self = {};
    var destroyed = false;
    var renderer, scene, camera, clock;
    var figure, ribbonMesh, ribbonCurve, ribbonDrawMax;
    var painGroup, galleryGroup, globeGroup, podiumGroup, hologramGroup, moduleGroup, summitGroup;
    var waypointLights = [];
    var keyLight, rimLight, spotLight;
    var starPoints;
    var mouse = { x: 0, y: 0 };
    var textures = [];
    var disposables = [];
    var rafId = null;
    var progress = 0;      // 0..1 global scroll progress across staged sections
    var summitPlayed = false;

    /* ---- renderer / scene / camera ---- */
    renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: TIER === 2 && !IS_MOBILE,
      alpha: true,
      powerPreference: 'high-performance'
    });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, TIER === 2 ? 2 : 1));
    renderer.setSize(window.innerWidth, window.innerHeight, false);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;

    scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2(0x0a0714, 0.028);

    camera = new THREE.PerspectiveCamera(46, window.innerWidth / window.innerHeight, 0.1, 220);
    camera.position.set(0, 2.2, 11);

    clock = new THREE.Clock();

    function track(obj) { disposables.push(obj); return obj; }

    /* ---- lighting ---- */
    scene.add(new THREE.AmbientLight(0x2a2140, 0.9));
    keyLight = new THREE.DirectionalLight(0x9d8cff, 0.8);
    keyLight.position.set(4, 8, 6);
    scene.add(keyLight);
    rimLight = new THREE.PointLight(PINK, 0, 26, 2);
    rimLight.position.set(-3, 3.5, -2.5);
    scene.add(rimLight);
    spotLight = new THREE.SpotLight(0xffffff, 0, 40, Math.PI / 7, 0.5, 1.5);
    spotLight.position.set(0, 14, 4);
    scene.add(spotLight);
    scene.add(spotLight.target);

    /* ---- starfield / dust (instanced points) ---- */
    (function makeStars() {
      var count = TIER === 2 ? 900 : 300;
      var geo = track(new THREE.BufferGeometry());
      var pos = new Float32Array(count * 3);
      for (var i = 0; i < count; i++) {
        pos[i * 3] = (Math.random() - 0.5) * 90;
        pos[i * 3 + 1] = Math.random() * 60 - 20;
        pos[i * 3 + 2] = (Math.random() - 0.5) * 90;
      }
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      var mat = track(new THREE.PointsMaterial({
        color: 0x8f7fd8, size: 0.08, transparent: true, opacity: 0.55,
        depthWrite: false, sizeAttenuation: true
      }));
      starPoints = new THREE.Points(geo, mat);
      scene.add(starPoints);
    })();

    /* ---- shared materials ---- */
    var figureMat = track(new THREE.MeshStandardMaterial({
      color: 0x1c1730, metalness: 0.55, roughness: 0.35,
      flatShading: true, emissive: 0x0d0a1a, emissiveIntensity: 0.6
    }));
    var glowMat = track(new THREE.MeshBasicMaterial({
      color: PINK, transparent: true, opacity: 0.9, toneMapped: false
    }));
    var platformMat = track(new THREE.MeshStandardMaterial({
      color: 0x110d1e, metalness: 0.6, roughness: 0.5, flatShading: true
    }));

    /* ---- abstract athletic silhouette figure (faceted, featureless) ---- */
    function buildFigure() {
      var g = new THREE.Group();

      function part(geoFactory, x, y, z, sx, sy, sz) {
        var geo = track(geoFactory());
        var m = new THREE.Mesh(geo, figureMat);
        m.position.set(x, y, z);
        if (sx) m.scale.set(sx, sy || sx, sz || sx);
        g.add(m);
        return m;
      }

      // Torso: tapered faceted core, athletic V shape
      part(function () { return new THREE.CylinderGeometry(0.32, 0.42, 1.15, 6); }, 0, 2.55, 0);
      // Chest cap
      part(function () { return new THREE.IcosahedronGeometry(0.36, 0); }, 0, 3.15, 0, 1.15, 0.85, 0.9);
      // Hips: strong faceted block, strength symbol
      part(function () { return new THREE.IcosahedronGeometry(0.46, 0); }, 0, 1.85, 0, 1.1, 0.8, 0.95);
      // Head: featureless faceted sphere
      part(function () { return new THREE.IcosahedronGeometry(0.24, 0); }, 0, 3.75, 0);

      // Legs: powerful faceted columns
      [-0.26, 0.26].forEach(function (x) {
        part(function () { return new THREE.CylinderGeometry(0.15, 0.11, 0.85, 6); }, x, 1.15, 0);
        part(function () { return new THREE.CylinderGeometry(0.12, 0.08, 0.8, 6); }, x, 0.42, 0.02);
        part(function () { return new THREE.IcosahedronGeometry(0.13, 0); }, x, 0.78, 0); // knee
      });

      // Arms
      [-0.52, 0.52].forEach(function (x, i) {
        var upper = part(function () { return new THREE.CylinderGeometry(0.1, 0.08, 0.62, 6); }, x, 2.85, 0);
        upper.rotation.z = i === 0 ? 0.35 : -0.35;
        var fore = part(function () { return new THREE.CylinderGeometry(0.08, 0.06, 0.58, 6); },
          x * 1.35, 2.3, 0.05);
        fore.rotation.z = i === 0 ? 0.18 : -0.18;
        part(function () { return new THREE.IcosahedronGeometry(0.11, 0); }, x * 1.05, 3.12, 0); // shoulder
      });

      // Core glow line
      var core = new THREE.Mesh(
        track(new THREE.CylinderGeometry(0.03, 0.03, 2.1, 6)), glowMat);
      core.position.set(0, 2.4, 0.12);
      core.material = track(new THREE.MeshBasicMaterial({
        color: PINK, transparent: true, opacity: 0.0, toneMapped: false
      }));
      core.name = 'coreGlow';
      g.add(core);

      // Platform
      var plat = new THREE.Mesh(track(new THREE.CylinderGeometry(1.5, 1.7, 0.18, 8)), platformMat);
      plat.position.y = -0.1;
      g.add(plat);
      var platRing = new THREE.Mesh(track(new THREE.TorusGeometry(1.6, 0.02, 8, 48)), glowMat);
      platRing.rotation.x = Math.PI / 2;
      platRing.position.y = 0.02;
      g.add(platRing);

      g.position.set(0, 0, 0);
      return g;
    }
    figure = buildFigure();
    scene.add(figure);

    /* ---- progress ribbon: CatmullRom tube, drawn by scroll ---- */
    (function buildRibbon() {
      var pts = [
        new THREE.Vector3(0, 0.1, 2.2),
        new THREE.Vector3(-3.5, 0.4, -3),
        new THREE.Vector3(-6, 1.5, -10),
        new THREE.Vector3(-2, 2.6, -17),
        new THREE.Vector3(4, 3.2, -22),
        new THREE.Vector3(8, 4.5, -30),
        new THREE.Vector3(3, 6.0, -38),
        new THREE.Vector3(-4, 7.5, -44),
        new THREE.Vector3(-2, 9.5, -52),
        new THREE.Vector3(2, 12.0, -60),
        new THREE.Vector3(0, 15.0, -68)
      ];
      ribbonCurve = new THREE.CatmullRomCurve3(pts, false, 'catmullrom', 0.4);
      var segs = TIER === 2 ? 320 : 120;
      var geo = track(new THREE.TubeGeometry(ribbonCurve, segs, 0.06, 8, false));
      var mat = track(new THREE.MeshBasicMaterial({
        color: PINK, transparent: true, opacity: 0.85, toneMapped: false
      }));
      ribbonMesh = new THREE.Mesh(geo, mat);
      ribbonDrawMax = geo.index.count;
      geo.setDrawRange(0, 0);
      scene.add(ribbonMesh);

      // 5 waypoint markers along ribbon (method section) - instanced
      var wpGeo = track(new THREE.OctahedronGeometry(0.22, 0));
      var wpMat = track(new THREE.MeshBasicMaterial({
        color: PINK, transparent: true, opacity: 0.0, toneMapped: false
      }));
      for (var i = 0; i < 5; i++) {
        var t = 0.55 + i * 0.09;
        var p = ribbonCurve.getPoint(t);
        var m = new THREE.Mesh(wpGeo, wpMat.clone());
        track(m.material);
        m.position.copy(p);
        scene.add(m);
        waypointLights.push(m);
      }
    })();

    /* ---- section 2: pain zones (dark ember orbs + shard fragments) ---- */
    (function buildPain() {
      painGroup = new THREE.Group();
      var orbGeo = track(new THREE.IcosahedronGeometry(0.5, 1));
      var orbMat = track(new THREE.MeshStandardMaterial({
        color: 0x1a0d12, roughness: 0.4, metalness: 0.3,
        emissive: 0x66132e, emissiveIntensity: 1.4, flatShading: true
      }));
      // 4 pain orbs orbiting the figure
      for (var i = 0; i < 4; i++) {
        var orb = new THREE.Mesh(orbGeo, orbMat);
        var a = (i / 4) * Math.PI * 2;
        orb.position.set(Math.cos(a) * 3.2, 1.6 + Math.sin(i * 1.7) * 0.8, Math.sin(a) * 3.2);
        orb.userData.baseAngle = a;
        orb.userData.baseY = orb.position.y;
        painGroup.add(orb);
      }
      // Mirror shard fragments - instanced
      var shardGeo = track(new THREE.TetrahedronGeometry(0.16, 0));
      var shardMat = track(new THREE.MeshStandardMaterial({
        color: 0x2b2340, metalness: 0.9, roughness: 0.15, flatShading: true
      }));
      var shardCount = TIER === 2 ? 60 : 20;
      var shards = new THREE.InstancedMesh(shardGeo, shardMat, shardCount);
      var dummy = new THREE.Object3D();
      for (var s = 0; s < shardCount; s++) {
        var ang = Math.random() * Math.PI * 2;
        var r = 2 + Math.random() * 3;
        dummy.position.set(Math.cos(ang) * r, Math.random() * 4, Math.sin(ang) * r);
        dummy.rotation.set(Math.random() * 3, Math.random() * 3, Math.random() * 3);
        dummy.scale.setScalar(0.6 + Math.random());
        dummy.updateMatrix();
        shards.setMatrixAt(s, dummy.matrix);
      }
      painGroup.add(shards);

      // Treadmill loop: flat ring implying running in place
      var loop = new THREE.Mesh(
        track(new THREE.TorusGeometry(2.4, 0.05, 6, 48)),
        track(new THREE.MeshBasicMaterial({ color: 0x3d1a2a, transparent: true, opacity: 0.7 })));
      loop.rotation.x = Math.PI / 2;
      loop.position.y = 0.15;
      painGroup.add(loop);
      painGroup.userData.loop = loop;

      painGroup.visible = false;
      painGroup.scale.setScalar(0.001);
      scene.add(painGroup);
    })();

    /* ---- section 4: transformation frame gallery ---- */
    (function buildGallery() {
      galleryGroup = new THREE.Group();
      galleryGroup.position.set(-6, 1.5, -10);
      var loader = new THREE.TextureLoader();
      loader.crossOrigin = 'anonymous';
      var frameGeo = track(new THREE.PlaneGeometry(1.6, 2.1));
      var borderGeo = track(new THREE.PlaneGeometry(1.72, 2.22));
      var borderMat = track(new THREE.MeshBasicMaterial({
        color: PINK, transparent: true, opacity: 0.35, toneMapped: false
      }));

      TRANSFORMATION_IMAGES.forEach(function (url, i) {
        var holder = new THREE.Group();
        var angle = -0.9 + (i / 7) * 1.8; // arc
        var r = 4.6;
        holder.position.set(Math.sin(angle) * r, 0.4 + (i % 2) * 1.1, -Math.cos(angle) * r + 2);
        holder.lookAt(0, 1.2, 3);

        var border = new THREE.Mesh(borderGeo, borderMat);
        border.position.z = -0.01;
        holder.add(border);

        var mat = track(new THREE.MeshBasicMaterial({ color: 0x1a1428, toneMapped: false }));
        var frame = new THREE.Mesh(frameGeo, mat);
        holder.add(frame);

        loader.load(url, function (tex) {
          if (destroyed) { tex.dispose(); return; }
          tex.colorSpace = THREE.SRGBColorSpace;
          textures.push(tex);
          mat.map = tex;
          mat.color.set(0xffffff);
          mat.needsUpdate = true;
        });

        galleryGroup.add(holder);
      });
      galleryGroup.visible = false;
      scene.add(galleryGroup);
    })();

    /* ---- section 5: wireframe globe ---- */
    (function buildGlobe() {
      globeGroup = new THREE.Group();
      globeGroup.position.set(-2, 3.6, -17);
      var globe = new THREE.Mesh(
        track(new THREE.SphereGeometry(1.9, 24, 16)),
        track(new THREE.MeshBasicMaterial({
          color: 0x6f5fb8, wireframe: true, transparent: true, opacity: 0.35
        })));
      globeGroup.add(globe);
      globeGroup.userData.globe = globe;

      // Pulsing client light points - instanced
      var n = 42;
      var dotGeo = track(new THREE.SphereGeometry(0.045, 6, 6));
      var dotMat = track(new THREE.MeshBasicMaterial({ color: PINK, toneMapped: false }));
      var dots = new THREE.InstancedMesh(dotGeo, dotMat, n);
      var d = new THREE.Object3D();
      for (var i = 0; i < n; i++) {
        var phi = Math.acos(2 * Math.random() - 1);
        var theta = Math.random() * Math.PI * 2;
        d.position.setFromSphericalCoords(1.92, phi, theta);
        d.updateMatrix();
        dots.setMatrixAt(i, d.matrix);
      }
      globeGroup.add(dots);
      globeGroup.userData.dots = dots;

      globeGroup.visible = false;
      globeGroup.scale.setScalar(0.001);
      scene.add(globeGroup);
    })();

    /* ---- section 6/8: blueprint book + floor modules (method) ---- */
    (function buildBookAndModules() {
      // Blueprint book
      var book = new THREE.Group();
      book.position.set(4, 3.4, -22);
      var pageMat = track(new THREE.MeshStandardMaterial({
        color: 0xd8d2ea, roughness: 0.8, metalness: 0.05
      }));
      var coverMat = track(new THREE.MeshStandardMaterial({
        color: 0x18122b, roughness: 0.4, metalness: 0.5,
        emissive: PINK, emissiveIntensity: 0.15
      }));
      var pages = new THREE.Mesh(track(new THREE.BoxGeometry(1.5, 0.25, 2.0)), pageMat);
      book.add(pages);
      var coverPivot = new THREE.Group();
      coverPivot.position.set(-0.75, 0.14, 0);
      var cover = new THREE.Mesh(track(new THREE.BoxGeometry(1.55, 0.06, 2.05)), coverMat);
      cover.position.x = 0.775;
      coverPivot.add(cover);
      book.add(coverPivot);
      book.userData.coverPivot = coverPivot;
      book.visible = false;
      scene.add(book);
      self._book = book;

      // Method floor modules: 4 rising slabs
      moduleGroup = new THREE.Group();
      moduleGroup.position.set(-4, 6.5, -44);
      var slabGeo = track(new THREE.BoxGeometry(1.4, 0.3, 1.4));
      var slabMat = track(new THREE.MeshStandardMaterial({
        color: 0x1a1430, metalness: 0.6, roughness: 0.4,
        emissive: PINK, emissiveIntensity: 0.08, flatShading: true
      }));
      for (var i = 0; i < 4; i++) {
        var slab = new THREE.Mesh(slabGeo, slabMat);
        slab.position.set((i - 1.5) * 1.9, -2, 0);
        slab.userData.targetY = 0.2 + i * 0.35;
        moduleGroup.add(slab);
      }
      moduleGroup.visible = false;
      scene.add(moduleGroup);
    })();

    /* ---- section 7: pricing podiums ---- */
    (function buildPodiums() {
      podiumGroup = new THREE.Group();
      podiumGroup.position.set(8, 4.5, -30);
      var mat = track(new THREE.MeshStandardMaterial({
        color: 0x161028, metalness: 0.7, roughness: 0.35, flatShading: true
      }));
      var pod6 = new THREE.Mesh(track(new THREE.CylinderGeometry(0.9, 1.05, 1.4, 8)), mat);
      pod6.position.set(-1.5, -3, 0);
      pod6.userData.targetY = 0.7;
      podiumGroup.add(pod6);
      var pod12 = new THREE.Mesh(track(new THREE.CylinderGeometry(1.0, 1.15, 2.3, 8)), mat);
      pod12.position.set(1.5, -3, 0);
      pod12.userData.targetY = 1.15;
      podiumGroup.add(pod12);

      // badge halo above 12-week podium
      var halo = new THREE.Mesh(
        track(new THREE.TorusGeometry(0.55, 0.035, 8, 40)),
        track(new THREE.MeshBasicMaterial({ color: PINK, transparent: true, opacity: 0.9, toneMapped: false })));
      halo.position.set(1.5, 2.9, 0);
      halo.rotation.x = Math.PI / 2.4;
      podiumGroup.add(halo);
      podiumGroup.userData.halo = halo;
      podiumGroup.userData.pods = [pod6, pod12];

      podiumGroup.visible = false;
      scene.add(podiumGroup);
    })();

    /* ---- section 9: AI hologram panels ---- */
    (function buildHolograms() {
      hologramGroup = new THREE.Group();
      hologramGroup.position.set(-2, 8, -52);
      var geo = track(new THREE.PlaneGeometry(1.3, 1.9));
      for (var i = 0; i < 3; i++) {
        var mat = track(new THREE.MeshBasicMaterial({
          color: 0x4de0ff, transparent: true, opacity: 0.14,
          side: THREE.DoubleSide, toneMapped: false
        }));
        var panel = new THREE.Mesh(geo, mat);
        var edge = new THREE.Mesh(
          track(new THREE.PlaneGeometry(1.38, 1.98)),
          track(new THREE.MeshBasicMaterial({
            color: PINK, transparent: true, opacity: 0.25, wireframe: true, toneMapped: false
          })));
        var holder = new THREE.Group();
        holder.add(panel);
        holder.add(edge);
        holder.userData.baseAngle = (i / 3) * Math.PI * 2;
        hologramGroup.add(holder);
      }
      hologramGroup.visible = false;
      scene.add(hologramGroup);
    })();

    /* ---- section 12: summit finale particles ---- */
    (function buildSummit() {
      summitGroup = new THREE.Group();
      summitGroup.position.set(0, 15, -68);
      var count = TIER === 2 ? 600 : 150;
      var geo = track(new THREE.BufferGeometry());
      var pos = new Float32Array(count * 3);
      var vel = new Float32Array(count * 3);
      for (var i = 0; i < count; i++) {
        pos[i * 3] = 0; pos[i * 3 + 1] = 0; pos[i * 3 + 2] = 0;
        var a = Math.random() * Math.PI * 2;
        var e = Math.random() * Math.PI;
        var sp = 1.5 + Math.random() * 3.5;
        vel[i * 3] = Math.cos(a) * Math.sin(e) * sp;
        vel[i * 3 + 1] = Math.cos(e) * sp * 0.9 + 1.2;
        vel[i * 3 + 2] = Math.sin(a) * Math.sin(e) * sp;
      }
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      var mat = track(new THREE.PointsMaterial({
        color: PINK, size: 0.12, transparent: true, opacity: 0.0,
        depthWrite: false, toneMapped: false
      }));
      var pts = new THREE.Points(geo, mat);
      summitGroup.add(pts);
      summitGroup.userData = { pts: pts, vel: vel, life: 0, active: false };
      scene.add(summitGroup);
    })();

    /* ---- camera path keyframes (one per section boundary) ---- */
    var figAnchor = new THREE.Vector3(0, 2, 0);
    var CAMERA_PATH = [
      // hero: slow drift, wide
      { pos: [0, 2.2, 11], look: [0, 2, 0], fov: 46 },
      // pain: low and close, orbs pressing in
      { pos: [1.6, 1.0, 4.2], look: [0, 1.8, 0], fov: 52 },
      // imagine: camera rises, figure straightens
      { pos: [-1.2, 3.6, 6.5], look: [0, 2.4, 0], fov: 44 },
      // transformations: sweep into the gallery arc
      { pos: [-6, 2.2, -4.5], look: [-6, 1.6, -10], fov: 48 },
      // results: globe
      { pos: [-4.5, 3.8, -11.5], look: [-2, 3.6, -17], fov: 46 },
      // blueprint: book under spotlight
      { pos: [2.5, 4.4, -17], look: [4, 3.4, -22], fov: 42 },
      // pricing: podiums
      { pos: [6, 6.2, -24.5], look: [8, 5.2, -30], fov: 46 },
      // value: pull wide, beam
      { pos: [4, 9, -28], look: [6, 5.5, -36], fov: 55 },
      // tools: holograms orbiting
      { pos: [-0.5, 8.6, -46.5], look: [-2, 8, -52], fov: 46 },
      // method: slabs + waypoints along ribbon
      { pos: [-5.5, 8.4, -38.5], look: [-4, 7, -44], fov: 48 },
      // coaches: eye-level trust shot
      { pos: [-1.5, 10.2, -47], look: [-2, 9.8, -52], fov: 40 },
      // faq / summit
      { pos: [0, 16.5, -60], look: [0, 15.5, -68], fov: 44 }
    ];
    // Mobile: simplified vertical descent path
    if (IS_MOBILE) {
      CAMERA_PATH = CAMERA_PATH.map(function (k, i) {
        return {
          pos: [0, 2.5 + i * 1.4, 10 - i * 6.8],
          look: [0, 2 + i * 1.3, -i * 7],
          fov: 50
        };
      });
    }

    var camPos = new THREE.Vector3().fromArray(CAMERA_PATH[0].pos);
    var camLook = new THREE.Vector3().fromArray(CAMERA_PATH[0].look);
    var v1 = new THREE.Vector3(), v2 = new THREE.Vector3();

    function applyCamera(globalT) {
      var segs = CAMERA_PATH.length - 1;
      var f = Math.min(Math.max(globalT, 0), 1) * segs;
      var i = Math.min(Math.floor(f), segs - 1);
      var local = f - i;
      // smoothstep ease within segments
      var e = local * local * (3 - 2 * local);
      var a = CAMERA_PATH[i], b = CAMERA_PATH[i + 1];
      camPos.set(
        a.pos[0] + (b.pos[0] - a.pos[0]) * e,
        a.pos[1] + (b.pos[1] - a.pos[1]) * e,
        a.pos[2] + (b.pos[2] - a.pos[2]) * e
      );
      camLook.set(
        a.look[0] + (b.look[0] - a.look[0]) * e,
        a.look[1] + (b.look[1] - a.look[1]) * e,
        a.look[2] + (b.look[2] - a.look[2]) * e
      );
      camera.fov = a.fov + (b.fov - a.fov) * e;
      camera.updateProjectionMatrix();
    }

    /* ---- per-section state values (updated by ScrollTrigger) ---- */
    var state = {
      painIn: 0, imagineIn: 0, galleryIn: 0, gallerySweep: 0,
      globeIn: 0, bookOpen: 0, podiumIn: 0, valueWide: 0,
      holoIn: 0, moduleIn: 0, coachWarm: 0, summitIn: 0,
      ribbon: 0
    };
    self.state = state;

    /* ---- render loop ---- */
    function render() {
      if (destroyed) return;
      rafId = requestAnimationFrame(render);
      var t = clock.getElapsedTime();
      var dt = Math.min(clock.getDelta ? 0.016 : 0.016, 0.05);

      // Figure idle breathing + posture
      var breathe = Math.sin(t * 1.4) * 0.02;
      figure.scale.y = 1 + breathe;
      // pain: slumped; imagine: straightens
      figure.rotation.x = 0.12 * state.painIn * (1 - state.imagineIn);
      figure.position.y = -0.15 * state.painIn * (1 - state.imagineIn);
      var core = figure.getObjectByName('coreGlow');
      if (core) core.material.opacity = 0.15 + state.imagineIn * 0.7;

      // Rim light ignites at imagine
      rimLight.intensity = state.imagineIn * 3.2 + state.coachWarm * 1.5;
      rimLight.color.setHex(state.coachWarm > 0.5 ? 0xff9a66 : PINK);
      spotLight.intensity = state.bookOpen * 4.5;
      spotLight.position.set(4, 12, -18);
      spotLight.target.position.set(4, 3.4, -22);

      // Ribbon draw
      ribbonMesh.geometry.setDrawRange(0, Math.floor(ribbonDrawMax * state.ribbon));

      // Pain orbs orbit and press in
      if (painGroup.visible) {
        var press = 3.4 - state.painIn * 1.6;
        painGroup.children.forEach(function (c, i) {
          if (c.userData.baseAngle !== undefined) {
            var a = c.userData.baseAngle + t * 0.4;
            c.position.x = Math.cos(a) * press;
            c.position.z = Math.sin(a) * press;
            c.position.y = c.userData.baseY + Math.sin(t * 1.2 + i) * 0.25;
            c.rotation.y += 0.01;
          }
        });
        if (painGroup.userData.loop) painGroup.userData.loop.rotation.z = t * 0.6;
      }

      // Gallery sweep
      if (galleryGroup.visible) {
        galleryGroup.rotation.y = state.gallerySweep * 1.2 - 0.6;
        galleryGroup.children.forEach(function (h, i) {
          h.position.y = 0.4 + (i % 2) * 1.1 + Math.sin(t * 0.8 + i) * 0.06;
        });
      }

      // Globe
      if (globeGroup.visible) {
        globeGroup.userData.globe.rotation.y = t * 0.25;
        globeGroup.userData.dots.rotation.y = t * 0.25;
        var pulse = 0.7 + Math.sin(t * 3) * 0.3;
        globeGroup.userData.dots.material.color.setHex(PINK).multiplyScalar(pulse);
      }

      // Book cover
      if (self._book.visible) {
        self._book.userData.coverPivot.rotation.z = state.bookOpen * 2.4;
        self._book.rotation.y = Math.sin(t * 0.3) * 0.08;
      }

      // Podiums rise
      if (podiumGroup.visible) {
        podiumGroup.userData.pods.forEach(function (p) {
          p.position.y = -3 + (p.userData.targetY + 3) * state.podiumIn;
        });
        podiumGroup.userData.halo.rotation.z = t * 0.8;
        podiumGroup.userData.halo.position.y = 2.9 * state.podiumIn + Math.sin(t * 1.5) * 0.08;
        podiumGroup.userData.halo.material.opacity = 0.9 * state.podiumIn * (1 - state.valueWide * 0.7);
      }

      // Holograms orbit
      if (hologramGroup.visible) {
        hologramGroup.children.forEach(function (h) {
          var a = h.userData.baseAngle + t * 0.35;
          h.position.set(Math.cos(a) * 2.4, Math.sin(t + a) * 0.3, Math.sin(a) * 2.4);
          h.lookAt(hologramGroup.position.x + 0, hologramGroup.position.y, hologramGroup.position.z + 6);
          h.children.forEach(function (m) {
            m.material.opacity = (m.material.wireframe ? 0.25 : 0.14) * state.holoIn;
          });
        });
      }

      // Modules rise
      if (moduleGroup.visible) {
        moduleGroup.children.forEach(function (s, i) {
          var localT = Math.min(Math.max(state.moduleIn * 4 - i * 0.6, 0), 1);
          s.position.y = -2 + (s.userData.targetY + 2) * localT;
        });
      }

      // Waypoints ignite one by one
      waypointLights.forEach(function (w, i) {
        var localT = Math.min(Math.max(state.moduleIn * 5 - i, 0), 1);
        w.material.opacity = localT;
        w.rotation.y = t * (0.5 + i * 0.1);
        w.scale.setScalar(0.7 + localT * 0.5 + Math.sin(t * 2 + i) * 0.08 * localT);
      });

      // Summit particle bloom
      var sd = summitGroup.userData;
      if (sd.active && sd.life < 4) {
        sd.life += dt;
        var arr = sd.pts.geometry.attributes.position.array;
        for (var i = 0; i < arr.length; i += 3) {
          arr[i] += sd.vel[i] * dt;
          arr[i + 1] += sd.vel[i + 1] * dt;
          sd.vel[i + 1] -= dt * 0.8;
          arr[i + 2] += sd.vel[i + 2] * dt;
        }
        sd.pts.geometry.attributes.position.needsUpdate = true;
        sd.pts.material.opacity = Math.max(0, 1 - sd.life / 4);
      }

      // Star drift
      starPoints.rotation.y = t * 0.008;

      // Camera: path + mouse parallax (max 3deg in hero)
      applyCamera(progress);
      camera.position.copy(camPos);
      v1.copy(camLook);
      if (!IS_MOBILE && TIER === 2) {
        var parallax = (1 - Math.min(progress * 6, 1)) * 0.0523; // ~3deg in hero, fades out
        var px = mouse.x * parallax * 4;
        var py = mouse.y * parallax * 2.5;
        v1.x += px;
        v1.y -= py;
      }
      camera.lookAt(v1);

      renderer.render(scene, camera);
    }

    /* ---- section visibility management ---- */
    function updateVisibility() {
      painGroup.visible = state.painIn > 0.01;
      painGroup.scale.setScalar(Math.max(state.painIn, 0.001));
      galleryGroup.visible = state.galleryIn > 0.01;
      globeGroup.visible = state.globeIn > 0.01;
      globeGroup.scale.setScalar(Math.max(state.globeIn, 0.001));
      self._book.visible = state.bookOpen > 0.005 || (progress > 0.38 && progress < 0.58);
      podiumGroup.visible = state.podiumIn > 0.01;
      hologramGroup.visible = state.holoIn > 0.01;
      moduleGroup.visible = state.moduleIn > 0.01;
    }

    /* ---- ScrollTrigger wiring (tier 2) ---- */
    function bindScroll() {
      if (!gsapReady) return;
      var main = document.getElementById('bc-main') || document.body;

      // Global progress across staged sections (hero through faq)
      var first = document.getElementById('hero');
      var last = document.getElementById('faq');
      if (first && last) {
        ScrollTrigger.create({
          trigger: first,
          endTrigger: last,
          start: 'top top',
          end: 'bottom bottom',
          scrub: 1.0,
          onUpdate: function (st) {
            progress = st.progress;
            state.ribbon = st.progress;
            updateVisibility();
          }
        });
      }

      function sectionScrub(id, onUpdate, scrub) {
        var el = document.getElementById(id);
        if (!el) return;
        ScrollTrigger.create({
          trigger: el,
          start: 'top bottom',
          end: 'bottom top',
          scrub: scrub || 0.9,
          onUpdate: function (st) { onUpdate(st.progress); updateVisibility(); }
        });
      }

      sectionScrub('pain', function (p) {
        state.painIn = p < 0.5 ? p * 2 : (1 - p) * 2;
      });
      sectionScrub('imagine', function (p) {
        state.imagineIn = Math.min(p * 1.6, 1);
      });
      sectionScrub('transformations', function (p) {
        state.galleryIn = p < 0.15 ? p / 0.15 : (p > 0.9 ? (1 - p) / 0.1 : 1);
        state.gallerySweep = p;
      }, 1.1);
      sectionScrub('results', function (p) {
        state.globeIn = p < 0.2 ? p / 0.2 : (p > 0.9 ? (1 - p) / 0.1 : 1);
      });
      sectionScrub('blueprint', function (p) {
        state.bookOpen = Math.min(Math.max((p - 0.15) / 0.5, 0), 1);
      });
      sectionScrub('pricing', function (p) {
        state.podiumIn = Math.min(p * 2.2, 1);
      }, 0.8);
      sectionScrub('value', function (p) {
        state.valueWide = p;
        state.podiumIn = Math.max(state.podiumIn, 1 - p * 0.5);
      });
      sectionScrub('tools', function (p) {
        state.holoIn = p < 0.2 ? p / 0.2 : (p > 0.9 ? (1 - p) / 0.1 : 1);
      });
      sectionScrub('method', function (p) {
        state.moduleIn = p;
      }, 1.2);
      sectionScrub('coaches', function (p) {
        state.coachWarm = p < 0.5 ? p * 2 : (1 - p) * 2;
      });

      // Summit finale fires once on faq entry
      ScrollTrigger.create({
        trigger: '#faq',
        start: 'top 70%',
        onEnter: function () {
          if (!summitPlayed) {
            summitPlayed = true;
            summitGroup.userData.active = true;
            state.ribbon = 1;
          }
        }
      });

      // Anchor deep links: jump instantly, ScrollTrigger recalcs from scroll pos
      document.querySelectorAll('a[href^="#"]').forEach(function (a) {
        a.addEventListener('click', function (e) {
          var id = a.getAttribute('href').slice(1);
          var target = document.getElementById(id);
          if (!target) return;
          e.preventDefault();
          if (lenis) {
            lenis.scrollTo(target, { immediate: true });
          } else {
            target.scrollIntoView();
          }
          ScrollTrigger.refresh();
        });
      });
    }

    /* ---- static frame for tier 1 ---- */
    function renderStaticFrame() {
      state.imagineIn = 1;
      state.ribbon = 0.3;
      progress = 0.05;
      updateVisibility();
      applyCamera(0.04);
      camera.position.copy(camPos);
      camera.lookAt(camLook);
      rimLight.intensity = 3;
      ribbonMesh.geometry.setDrawRange(0, Math.floor(ribbonDrawMax * 0.3));
      renderer.render(scene, camera);
    }

    /* ---- events ---- */
    function onResize() {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight, false);
      if (TIER === 1) renderStaticFrame();
    }
    window.addEventListener('resize', onResize);

    function onMouse(e) {
      mouse.x = (e.clientX / window.innerWidth) * 2 - 1;
      mouse.y = (e.clientY / window.innerHeight) * 2 - 1;
    }
    if (!IS_MOBILE && TIER === 2) window.addEventListener('mousemove', onMouse, { passive: true });

    /* ---- destroy: called when visitor reaches faq (after finale delay) ---- */
    var destroyRequested = false;
    self.requestDestroy = function () {
      if (destroyRequested) return;
      destroyRequested = true;
      if (!summitPlayed) {
        summitPlayed = true;
        summitGroup.userData.active = true;
      }
      // Let the summit bloom play, then tear down
      setTimeout(self.destroy, 4500);
    };

    self.destroy = function () {
      if (destroyed) return;
      destroyed = true;
      if (rafId) cancelAnimationFrame(rafId);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('mousemove', onMouse);
      if (gsapReady) {
        ScrollTrigger.getAll().forEach(function (st) {
          // keep DOM-only triggers alive; kill only scene scrubs is complex,
          // safe here because canvas world is done and page below faq is static
          if (st.vars && st.vars.onUpdate) st.kill();
        });
      }
      disposables.forEach(function (d) {
        try { if (d.dispose) d.dispose(); } catch (e) {}
      });
      textures.forEach(function (t) { try { t.dispose(); } catch (e) {} });
      try { renderer.dispose(); } catch (e) {}
      if (canvas.parentNode) canvas.parentNode.removeChild(canvas);
      document.body.classList.add('bc-world-destroyed');
    };

    /* ---- boot ---- */
    if (TIER === 2) {
      bindScroll();
      canvas.classList.add('is-live');
      render();
    } else {
      // Tier 1: one composed static frame
      canvas.classList.add('is-live');
      renderStaticFrame();
    }

    return self;
  }

  /* --------------------------------------------------------------------- */
  /* Lazy WebGL boot after LCP: window load + idle callback                 */
  /* --------------------------------------------------------------------- */
  function bootWorld() {
    if (TIER === 0) {
      var c = document.getElementById('bc-world');
      if (c && c.parentNode) c.parentNode.removeChild(c);
      return;
    }
    if (!window.THREE) {
      // Module import map may still be resolving; retry briefly
      var tries = 0;
      var iv = setInterval(function () {
        tries++;
        if (window.THREE) {
          clearInterval(iv);
          world = World();
        } else if (tries > 40) {
          clearInterval(iv);
          document.body.classList.remove('bc-tier-' + TIER);
          document.body.classList.add('bc-tier-0');
        }
      }, 150);
      return;
    }
    world = World();
  }

  function afterLCP(fn) {
    function idle() {
      if ('requestIdleCallback' in window) {
        requestIdleCallback(fn, { timeout: 2500 });
      } else {
        setTimeout(fn, 1200);
      }
    }
    if (document.readyState === 'complete') {
      idle();
    } else {
      window.addEventListener('load', idle, { once: true });
    }
  }

  afterLCP(bootWorld);

})();
