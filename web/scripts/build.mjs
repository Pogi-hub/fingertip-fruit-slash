// Builds the static site into dist/: the pages, plus the hand tracker's files
// (MediaPipe Tasks Vision and the hand model) under /mp/, so the game loads
// everything from its own domain instead of two third-party CDNs.
import {cp, mkdir, readFile, rm, stat, writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const dist = path.join(root, 'dist');
const TASKS_VERSION = '0.10.14';   // keep in step with package.json and play.html
const MODEL_URL = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';
const MODEL_MD5 = '15318430ea3851670fe9914116a9cfad';   // as published by Google Cloud Storage
const MODEL_FILE = 'hand_landmarker-float16-v1.task';
const PAGES = ['index.html', 'play.html', 'fruit-art.js', 'hand-worker.js', 'icon.png'];

const mp = path.join(dist, 'mp', TASKS_VERSION);
await rm(dist, {recursive: true, force: true});
await mkdir(path.join(dist, 'mp', 'models'), {recursive: true});
await mkdir(mp, {recursive: true});
for (const f of PAGES) await cp(path.join(root, f), path.join(dist, f));

const pkg = path.join(root, 'node_modules', '@mediapipe', 'tasks-vision');
const {version} = JSON.parse(await readFile(path.join(pkg, 'package.json'), 'utf8'));
if (version !== TASKS_VERSION) throw new Error(`@mediapipe/tasks-vision is ${version}, expected ${TASKS_VERSION}. Run npm ci.`);
await cp(path.join(pkg, 'vision_bundle.mjs'), path.join(mp, 'vision_bundle.mjs'));
// The CommonJS build is what the tracking worker loads with importScripts.
// Named .js so browsers serve it with a script MIME type.
await cp(path.join(pkg, 'vision_bundle.cjs'), path.join(mp, 'vision_bundle.js'));
await cp(path.join(pkg, 'wasm'), path.join(mp, 'wasm'), {recursive: true});

// The model isn't on npm: download it once (cached in node_modules/.cache) and check it
const cached = path.join(root, 'node_modules', '.cache', MODEL_FILE);
let model;
try { model = await readFile(cached); } catch {
  const res = await fetch(MODEL_URL);
  if (!res.ok) throw new Error(`Downloading the hand model failed: HTTP ${res.status}`);
  model = Buffer.from(await res.arrayBuffer());
  await mkdir(path.dirname(cached), {recursive: true});
  await writeFile(cached, model);
}
const md5 = createHash('md5').update(model).digest('hex');
if (md5 !== MODEL_MD5) throw new Error(`Hand model checksum mismatch: got ${md5}, expected ${MODEL_MD5}`);
await writeFile(path.join(dist, 'mp', 'models', MODEL_FILE), model);

const size = async p => ((await stat(p)).size / 1e6).toFixed(1) + ' MB';
console.log(`Built dist/ with MediaPipe ${TASKS_VERSION}: wasm ${await size(path.join(mp, 'wasm', 'vision_wasm_internal.wasm'))}, model ${await size(path.join(dist, 'mp', 'models', MODEL_FILE))}`);
