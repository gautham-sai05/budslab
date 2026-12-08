/* BudsLab — stylised earbuds render (original model; not a product clone). */
(function () {
  const canvas = document.getElementById('scene');
  if (!canvas || !window.THREE) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.outputEncoding = THREE.sRGBEncoding;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 100);
  camera.position.set(0, 0.25, 7.2);

  // lights — key, cool rim, warm fill + soft ambient for a product-render feel
  scene.add(new THREE.AmbientLight(0x8ea3c6, 0.55));
  const key = new THREE.DirectionalLight(0xffffff, 1.35); key.position.set(3, 5, 4); scene.add(key);
  const rim = new THREE.DirectionalLight(0x6ea8ff, 1.1); rim.position.set(-5, 1, -3); scene.add(rim);
  const fill = new THREE.DirectionalLight(0xb9c7e0, 0.5); fill.position.set(-2, -3, 3); scene.add(fill);

  const shell = new THREE.MeshStandardMaterial({ color: 0xf6f8fc, metalness: 0.25, roughness: 0.32 });
  const accent = new THREE.MeshStandardMaterial({ color: 0xdfe8f7, metalness: 0.6, roughness: 0.25 });

  function earbud() {
    const g = new THREE.Group();
    // body: soft ovoid
    const body = new THREE.Mesh(new THREE.SphereGeometry(0.62, 48, 48), shell);
    body.scale.set(1, 1.08, 1.16); g.add(body);
    // nozzle
    const noz = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.3, 0.42, 36), accent);
    noz.rotation.z = Math.PI / 2.1; noz.position.set(0.5, 0.12, 0.1); g.add(noz);
    const tip = new THREE.Mesh(new THREE.SphereGeometry(0.27, 32, 32), accent);
    tip.position.set(0.78, 0.04, 0.1); g.add(tip);
    // stem
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.14, 1.15, 36), shell);
    stem.position.set(-0.12, -0.95, 0.02); stem.rotation.z = 0.12; g.add(stem);
    const base = new THREE.Mesh(new THREE.SphereGeometry(0.15, 24, 24), shell);
    base.position.set(-0.26, -1.5, 0.02); g.add(base);
    // sensor dot
    const dot = new THREE.Mesh(new THREE.CircleGeometry(0.07, 24),
      new THREE.MeshStandardMaterial({ color: 0x6ea8ff, emissive: 0x2a4e8a, emissiveIntensity: 0.6, roughness: 0.4 }));
    dot.position.set(0.0, -0.55, 0.42); g.add(dot);
    return g;
  }

  const group = new THREE.Group();
  const left = earbud(); left.position.set(-1.35, 0.1, 0); left.rotation.set(0.1, 0.5, 0.15);
  const right = earbud(); right.position.set(1.35, 0.1, 0); right.rotation.set(0.1, -0.5, -0.15); right.scale.x = -1;
  group.add(left, right); group.rotation.x = 0.12; scene.add(group);

  function resize() {
    const w = canvas.clientWidth || canvas.parentElement.clientWidth;
    const h = canvas.clientHeight || canvas.parentElement.clientHeight;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(canvas.parentElement); resize();

  let t = 0;
  function loop() {
    t += 0.016;
    if (!reduce) {
      group.rotation.y = Math.sin(t * 0.25) * 0.5;
      left.position.y = 0.1 + Math.sin(t * 1.1) * 0.06;
      right.position.y = 0.1 + Math.sin(t * 1.1 + 1.0) * 0.06;
    }
    renderer.render(scene, camera);
    requestAnimationFrame(loop);
  }
  loop();

  window.BudsScene = {
    setConnected(ok) {
      const c = ok ? 0x6ea8ff : 0x5b6474;
      left.children.forEach(m => m.material && m.material.emissive && m.material.emissive.setHex(ok ? 0x2a4e8a : 0x1a1d24));
    }
  };
})();
