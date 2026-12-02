# Vendored renderer bundles

These bundles are embedded into generated browser pages. They are pinned by `package.json` and `package-lock.json` in this directory; run `python engine/components/browser/tools/build_vendor.py` after `npm ci --prefix engine/components/browser/vendor` to rebuild.

- Three.js **0.187.0**, MIT, copyright three.js authors. Source: https://www.npmjs.com/package/three and https://threejs.org/license/. Bundle: `three.bundle.js`.
- D3 **7.9.0**, ISC, copyright 2010–2024 Mike Bostock. Source: https://www.npmjs.com/package/d3. Bundle: `d3.min.js`.

License texts are included in `THREE-LICENSE.txt` and `D3-LICENSE.txt`. The generated VideoForge page contains the legal comments retained in each bundle.
