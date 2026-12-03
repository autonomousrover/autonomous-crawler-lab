// Local, dependency-free source-image replay. No trajectory or camera pose is invented.
const dataBase = new URL('../../results/afton/', import.meta.url);
const $ = id => document.getElementById(id);
const controls = {previous: $('previous'), next: $('next'), play: $('play'), seek: $('seek'), speed: $('speed')};
const photoElements = [...document.querySelectorAll('img[data-variant]')];
const canvas = $('route-map');
let frames = [], manifest, selected = 0, playing = false, timer, generation = 0, projected = [];

const asset = path => new URL(path, dataBase).href;
const elapsed = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
const number = (value, digits = 1) => Number.isFinite(value) ? value.toFixed(digits) : 'unknown';
function message(text, error = false) {
  $('status').textContent = text;
  $('status').dataset.error = String(error);
}
function setPlaying(value) {
  clearTimeout(timer);
  playing = value;
  controls.play.textContent = value ? 'Pause' : 'Play';
  controls.play.setAttribute('aria-pressed', String(value));
}
function link(element, href, text) {
  element.href = href;
  if (text !== undefined) element.textContent = text;
}
function validate(data) {
  if (!Array.isArray(data.frames) || !data.frames.length) throw new Error('The manifest has no recorded source frames.');
  const variants = photoElements.map(image => image.dataset.variant);
  data.frames.forEach((frame, index) => {
    const required = ['longitude', 'latitude', 'easting_m', 'northing_m', 'capture_s', 'distance_raw_gps_m'];
    if (!frame.id || required.some(key => !Number.isFinite(frame[key]))) throw new Error(`Frame ${index + 1} has incomplete position or timing metadata.`);
    if (index && frame.capture_s <= data.frames[index - 1].capture_s) throw new Error('Source capture times are not strictly increasing.');
    if (variants.some(key => typeof frame.variants?.[key]?.path !== 'string')) throw new Error(`Frame ${index + 1} is missing a required image variant.`);
  });
}
function frameDetails(frame) {
  controls.seek.value = selected;
  controls.seek.setAttribute('aria-valuetext', `Photograph ${selected + 1} of ${frames.length}, ${frame.capture_s} seconds after the first capture`);
  controls.previous.disabled = selected === 0;
  controls.next.disabled = selected === frames.length - 1;
  $('time').textContent = `${elapsed(frame.capture_s)} / ${elapsed(frames.at(-1).capture_s)}`;
  const label = `Frame ${selected + 1} / ${frames.length} · +${frame.capture_s.toFixed(0)} s`;
  document.querySelectorAll('[data-frame-label]').forEach(element => { element.textContent = label; });
  link($('image-link'), frame.image_url, `Mapillary ${frame.id} ↗`);
  const date = new Date(frame.capture_ms);
  $('capture-date').textContent = Number.isFinite(date.getTime()) ? date.toISOString().replace('T', ' ').replace('.000Z', ' UTC') : `+${frame.capture_s} s from first capture`;
  $('coordinates').textContent = `${frame.latitude.toFixed(6)}° latitude, ${frame.longitude.toFixed(6)}° longitude`;
  $('distance').textContent = `${number(frame.distance_raw_gps_m)} m along raw GPS polyline`;
  $('heading').textContent = Number.isFinite(frame.heading_metadata_deg) ? `${number(frame.heading_metadata_deg, 0)}° provider heading` : 'Provider heading unavailable';
  const creator = frame.creator?.username || manifest.creator?.username || 'Mapillary contributor';
  link($('creator-link'), `https://www.mapillary.com/app/?username=${encodeURIComponent(creator)}`, creator);
  link($('license-link'), manifest.license_url || 'https://creativecommons.org/licenses/by-sa/4.0/', manifest.license?.replaceAll('-', ' ') || 'CC BY-SA4.0');
  document.querySelectorAll('[data-image-download]').forEach(element => link(element, asset(frame.variants[element.dataset.imageDownload].path)));
  document.querySelectorAll('.stage-nav a').forEach(element => {
    if (/\/(route|camera)\.html$/.test(new URL(element.href).pathname)) {
      const url = new URL(element.href); url.searchParams.set('frame', selected); element.href = url.href;
    }
  });
  const current = new URL(location.href);
  current.searchParams.set('frame', selected);
  history.replaceState(null, '', current);
  drawMap();
}
function decodedImage(src) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error('Image file could not be loaded.'));
    image.src = src;
  });
}
async function showFrame(index) {
  clearTimeout(timer);
  selected = Math.max(0, Math.min(frames.length - 1, Math.round(index)));
  const frame = frames[selected], ticket = ++generation;
  frameDetails(frame);
  photoElements.forEach(image => {
    image.closest('.photo-shell').dataset.state = 'loading';
    image.closest('.photo-shell').querySelector('.load-state').textContent = `Loading frame ${selected + 1}…`;
  });
  try {
    // Reveal only when every displayed variant has loaded; never show mixed frames.
    const images = await Promise.all(photoElements.map(image => decodedImage(asset(frame.variants[image.dataset.variant].path))));
    if (ticket !== generation) return;
    images.forEach((loaded, index) => {
      const image = photoElements[index];
      image.src = loaded.src;
      image.alt = `Afton trail source photograph ${selected + 1} of ${frames.length}, ${image.dataset.variant} variant, captured ${frame.capture_s} seconds after the first frame`;
      image.closest('.photo-shell').dataset.state = 'ready';
    });
    message(`Source frame ${selected + 1} of ${frames.length} · ${frame.capture_s} s after first capture · recorded image replay`);
    if (playing && selected < frames.length - 1) {
      const delay = (frames[selected + 1].capture_s - frame.capture_s) * 1000 / Number(controls.speed.value);
      timer = setTimeout(() => { if (playing) showFrame(selected + 1); }, delay);
    } else if (playing) setPlaying(false);
  } catch (error) {
    if (ticket !== generation) return;
    setPlaying(false);
    photoElements.forEach(image => {
      image.closest('.photo-shell').dataset.state = 'error';
      image.closest('.photo-shell').querySelector('.load-state').textContent = 'Image unavailable. Choose another frame or open the source link below.';
    });
    message(`Could not load every image for frame ${selected + 1}. Playback paused; metadata and source links remain available. ${error.message}`, true);
  }
}
function userSelect(index) {
  setPlaying(false);
  showFrame(index);
}
function togglePlay() {
  if (!frames.length) return;
  if (playing) { setPlaying(false); return; }
  setPlaying(true);
  showFrame(selected === frames.length - 1 ? 0 : selected);
}
function gridStep(span) {
  const rough = Math.max(1, span / 5), scale = 10 ** Math.floor(Math.log10(rough));
  return [1, 2, 5, 10].find(value => value * scale >= rough) * scale;
}
function drawMap() {
  if (!frames.length || !canvas) return;
  const bounds = canvas.getBoundingClientRect();
  const width = bounds.width, height = bounds.height;
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * ratio); canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext('2d');
  ctx.scale(ratio, ratio);
  ctx.clearRect(0, 0, width, height);
  const origin = frames[0];
  const points = frames.map(frame => [frame.easting_m - origin.easting_m, frame.northing_m - origin.northing_m]);
  const east = points.map(point => point[0]), north = points.map(point => point[1]);
  const minX = Math.min(...east), maxX = Math.max(...east), minY = Math.min(...north), maxY = Math.max(...north);
  const plot = {x: 57, y: 29, width: Math.max(1, width - 81), height: Math.max(1, height - 78)};
  const scale = Math.min(plot.width / (maxX - minX + 24), plot.height / (maxY - minY + 24));
  const midX = (maxX + minX) / 2, midY = (maxY + minY) / 2;
  const transform = ([x, y]) => [plot.x + plot.width / 2 + (x - midX) * scale, plot.y + plot.height / 2 - (y - midY) * scale];
  projected = points.map(transform);
  const visible = {minX: midX - plot.width / scale / 2, maxX: midX + plot.width / scale / 2, minY: midY - plot.height / scale / 2, maxY: midY + plot.height / scale / 2};
  const step = gridStep(Math.max(plot.width, plot.height) / scale);
  ctx.font = '11px system-ui'; ctx.lineWidth = 1;
  for (let x = Math.ceil(visible.minX / step) * step; x <= visible.maxX; x += step) {
    const px = transform([x, 0])[0]; ctx.strokeStyle = '#e1e5dc'; ctx.beginPath(); ctx.moveTo(px, plot.y); ctx.lineTo(px, plot.y + plot.height); ctx.stroke();
    ctx.fillStyle = '#53665f'; ctx.textAlign = 'center'; ctx.fillText(String(Math.round(x)), px, plot.y + plot.height + 18);
  }
  for (let y = Math.ceil(visible.minY / step) * step; y <= visible.maxY; y += step) {
    const py = transform([0, y])[1]; ctx.strokeStyle = '#e1e5dc'; ctx.beginPath(); ctx.moveTo(plot.x, py); ctx.lineTo(plot.x + plot.width, py); ctx.stroke();
    ctx.fillStyle = '#53665f'; ctx.textAlign = 'right'; ctx.fillText(String(Math.round(y)), plot.x - 8, py + 4);
  }
  ctx.strokeStyle = '#bdc8ba'; ctx.strokeRect(plot.x, plot.y, plot.width, plot.height);
  ctx.textAlign = 'center'; ctx.fillStyle = '#53665f'; ctx.fillText('East from first photo (m)', plot.x + plot.width / 2, height - 8);
  ctx.save(); ctx.translate(14, plot.y + plot.height / 2); ctx.rotate(-Math.PI / 2); ctx.fillText('North from first photo (m)', 0, 0); ctx.restore();
  ctx.textAlign = 'right'; ctx.font = '600 11px system-ui'; ctx.fillStyle = '#256052'; ctx.fillText('N ↑   E →', width - 22, 16);
  const polyline = (points, color, lineWidth) => {
    ctx.strokeStyle = color; ctx.lineWidth = lineWidth; ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.beginPath();
    points.forEach(([x, y], index) => index ? ctx.lineTo(x, y) : ctx.moveTo(x, y)); ctx.stroke();
  };
  polyline(projected, '#94a999', 2);
  polyline(projected.slice(0, selected + 1), '#256052', 2.8);
  projected.forEach(([x, y]) => { ctx.fillStyle = '#819b87'; ctx.beginPath(); ctx.arc(x, y, 2, 0, Math.PI * 2); ctx.fill(); });
  function marker(index, color, label, below) {
    const [x, y] = projected[index];
    ctx.fillStyle = color; ctx.strokeStyle = '#fffdf8'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, 5.5, 0, 2 * Math.PI); ctx.fill(); ctx.stroke();
    ctx.font = '600 11px system-ui'; ctx.textAlign = x > width / 2 ? 'right' : 'left';
    const labelX = x + (x > width / 2 ? -10 : 10), labelY = y + (below ? 17 : -10);
    ctx.lineWidth = 4; ctx.strokeStyle = '#fffdf8'; ctx.strokeText(label, labelX, labelY); ctx.fillStyle = color; ctx.fillText(label, labelX, labelY);
  }
  marker(0, '#256052', 'Start · 1', false);
  marker(frames.length - 1, '#a65f2d', `End · ${frames.length}`, true);
  const [x, y] = projected[selected];
  ctx.beginPath(); ctx.arc(x, y, 8, 0, 2 * Math.PI); ctx.fillStyle = '#e6bf77'; ctx.fill();
  ctx.beginPath(); ctx.arc(x, y, 4.3, 0, 2 * Math.PI); ctx.fillStyle = '#213942'; ctx.fill();
  if (selected && selected < frames.length - 1) marker(selected, '#213942', `Photo ${selected + 1}`, false);
  canvas.setAttribute('aria-label', `Ordered source photo GPS locations in metres, north up. Selected photograph ${selected + 1} of ${frames.length}. Start and end are labeled. Use arrow keys or the frame slider to navigate.`);
}
canvas?.addEventListener('click', event => {
  if (!projected.length) return;
  const rect = canvas.getBoundingClientRect(), x = event.clientX - rect.left, y = event.clientY - rect.top;
  let closest = 0, distance = Infinity;
  projected.forEach(([px, py], index) => { const squared = (px - x) ** 2 + (py - y) ** 2; if (squared < distance) { closest = index; distance = squared; } });
  userSelect(closest);
});
controls.previous.addEventListener('click', () => userSelect(selected - 1));
controls.next.addEventListener('click', () => userSelect(selected + 1));
controls.play.addEventListener('click', togglePlay);
controls.seek.addEventListener('input', () => userSelect(Number(controls.seek.value)));
controls.speed.addEventListener('change', () => { if (playing) showFrame(selected); });
document.addEventListener('keydown', event => {
  if (!frames.length || event.altKey || event.ctrlKey || event.metaKey) return;
  // Native inputs keep their own keyboard behavior, including range/Home/End.
  if (event.target.closest('input, select, textarea, button, a')) return;
  const actions = {ArrowLeft: () => userSelect(selected - 1), ArrowRight: () => userSelect(selected + 1), Home: () => userSelect(0), End: () => userSelect(frames.length - 1), ' ': togglePlay};
  if (actions[event.key]) { event.preventDefault(); actions[event.key](); }
});
document.addEventListener('visibilitychange', () => { if (document.hidden) setPlaying(false); });
window.addEventListener('pagehide', () => setPlaying(false));
new ResizeObserver(drawMap).observe(canvas);

async function start() {
  document.querySelectorAll('[data-evidence]').forEach(element => link(element, asset(element.dataset.evidence)));
  try {
    const response = await fetch(asset('photos.json'));
    if (!response.ok) throw new Error(`Frame manifest returned HTTP ${response.status}.`);
    manifest = await response.json(); validate(manifest); frames = manifest.frames;
    let stats = null;
    try { const response = await fetch(asset('route-summary.json')); if (response.ok) stats = await response.json(); } catch { /* The frame manifest remains sufficient for replay. */ }
    const duration = frames.at(-1).capture_s;
    $('stat-frames').textContent = frames.length;
    $('stat-duration').textContent = `${duration.toFixed(0)} s`;
    $('stat-distance').textContent = `${number(stats?.raw_gps_length_m ?? frames.at(-1).distance_raw_gps_m)} m`;
    $('stat-gap').textContent = stats ? `${number(stats.max_gap_m)} m` : 'Unavailable';
    $('sequence').textContent = `Sequence ${manifest.sequence || 'identifier unavailable'} · ${frames.length} recorded frames. Provider GPS uncertainty is unknown. ${manifest.crs ? `Map coordinates projected in ${manifest.crs}; axes show metres from the first photo.` : ''}`;
    controls.seek.max = frames.length - 1;
    Object.values(controls).forEach(element => { element.disabled = false; });
    const requested = Number(new URL(location.href).searchParams.get('frame'));
    await showFrame(Number.isFinite(requested) ? requested : 0);
  } catch (error) {
    message(`Recorded source images could not be opened. ${error.message} Serve this page with its results/afton assets over HTTP; raw evidence links are below.`, true);
    photoElements.forEach(image => { image.closest('.photo-shell').dataset.state = 'error'; image.closest('.photo-shell').querySelector('.load-state').textContent = 'Recorded data unavailable.'; });
  }
}
start();
