const path = require('node:path');
const esbuild = require('esbuild');

esbuild.build({
  absWorkingDir: __dirname,
  entryPoints: {showroom: 'showroom/index.jsx'},
  outdir: 'showroom-dist',
  bundle: true,
  minify: true,
  splitting: true,
  format: 'esm',
  define: {'process.env.NODE_ENV': '"production"'},
  target: ['es2022'],
}).catch(() => {process.exitCode=1});
