import { transform } from 'esbuild';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const distDir = path.join(appDir, 'dist');
const failures = [];
const check = (cond, message) => {
  console.log(`${cond ? '[OK]' : '[FAIL]'} ${message}`);
  if (!cond) failures.push(message);
};

const indexHtml = fs.readFileSync(path.join(distDir, 'index.html'), 'utf8');
check(indexHtml.includes('X-UA-Compatible'), 'admin dist/index.html has X-UA-Compatible meta');
check(indexHtml.includes('browser-compat-check.js'), 'admin dist/index.html includes browser-compat-check.js');
check(indexHtml.indexOf('browser-compat-check.js') < indexHtml.indexOf('type="module"'), 'admin browser-compat-check.js appears before module entry');
check(fs.existsSync(path.join(distDir, 'browser-compat-check.js')), 'admin browser-compat-check.js emitted');
check(fs.existsSync(path.join(distDir, 'pdfjs', 'pdf.worker.compat.mjs')), 'admin PDF compat worker emitted');

const workerCode = fs.readFileSync(path.join(distDir, 'pdfjs', 'pdf.worker.compat.mjs'), 'utf8');
check(workerCode.includes('asyncIterator'), 'admin PDF compat worker includes asyncIterator polyfill');
await transform(workerCode, { loader: 'js', target: 'chrome93' });
check(true, 'admin PDF compat worker passes chrome93 syntax check');

if (failures.length > 0) {
  console.error('Admin legacy check FAILED');
  process.exit(1);
}
console.log('Admin legacy check PASSED');
