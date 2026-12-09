// Hand tracking on a background thread, so the game keeps drawing smoothly
// while MediaPipe works on a camera frame.
//
// A classic (not module) worker on purpose: MediaPipe loads its wasm helper
// with importScripts when it runs in a worker, and module workers don't have
// importScripts.
//
// Messages in:  {type: 'init', bundle, wasm, model, options}
//               {type: 'options', options}
//               {type: 'frame', bitmap, ts}   (the bitmap is transferred and closed here)
// Messages out: {type: 'ready', delegate} | {type: 'error', message}
//               {type: 'result', ts, ms, landmarks, worldLandmarks, handedness}

let landmarker = null;
let latest = null, scheduled = false;   // newest frame waiting to be tracked

function plain(list) {   // structured-clone-friendly copy of MediaPipe's result arrays
  return (list || []).map(hand => hand.map(p => ({x: p.x, y: p.y, z: p.z})));
}

self.onmessage = async ({data}) => {
  if (data.type === 'init') {
    try {
      self.exports = {};   // the CommonJS bundle writes its exports here
      importScripts(data.bundle);
      const {HandLandmarker, FilesetResolver} = self.exports;
      const files = await FilesetResolver.forVisionTasks(data.wasm);
      const make = delegate => HandLandmarker.createFromOptions(files, {
        baseOptions: {modelAssetPath: data.model, delegate},
        runningMode: 'VIDEO',
        ...data.options,
      });
      let delegate = 'GPU';
      try { landmarker = await make('GPU'); }
      catch (e) { delegate = 'CPU'; landmarker = await make('CPU'); }
      // Warm up: the first frame is slow (the GPU compiles its shaders), so do
      // it now, while the game still says "Loading hand tracker"
      const blank = new OffscreenCanvas(256, 144);
      blank.getContext('2d').fillRect(0, 0, 256, 144);
      const bmp = await createImageBitmap(blank);
      try { landmarker.detectForVideo(bmp, 1); } catch (e) {}
      bmp.close();
      self.postMessage({type: 'ready', delegate});
    } catch (e) {
      self.postMessage({type: 'error', message: String(e && e.message || e)});
    }
    return;
  }
  if (data.type === 'options') {
    if (landmarker) { try { await landmarker.setOptions(data.options); } catch (e) {} }
    return;
  }
  if (data.type === 'frame') {
    // Keep only the newest frame: if several arrived while we were busy, the
    // older ones are stale and tracking them would only add lag
    if (latest) latest.bitmap.close();
    latest = data;
    if (!scheduled) { scheduled = true; setTimeout(trackLatest, 0); }
  }
};

function trackLatest() {
  scheduled = false;
  const frame = latest;
  latest = null;
  if (!frame) return;
  const {bitmap, ts} = frame;
  if (!landmarker) { bitmap.close(); self.postMessage({type: 'result', ts, ms: 0, landmarks: [], worldLandmarks: [], handedness: []}); return; }
  const t0 = performance.now();
  let res = null;
  try { res = landmarker.detectForVideo(bitmap, ts); } catch (e) { res = null; }
  const ms = performance.now() - t0;
  bitmap.close();
  self.postMessage({
    type: 'result', ts, ms,
    landmarks: plain(res && res.landmarks),
    worldLandmarks: plain(res && res.worldLandmarks),
    handedness: (res && (res.handedness || res.handednesses) || []).map(c => c.map(k => ({score: k.score, categoryName: k.categoryName}))),
  });
}
