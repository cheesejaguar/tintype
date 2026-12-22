// Older iOS Safari applies :active to a tapped element only when the page
// listens for touches. This listener does nothing else.
document.addEventListener('touchstart', () => {}, { passive: true });

const status = document.getElementById('copy-status');
const resetTimers = new WeakMap();

function selectCommand(command) {
  const selection = window.getSelection();
  if (!selection) return;
  const range = document.createRange();
  range.selectNodeContents(command);
  selection.removeAllRanges();
  selection.addRange(range);
}

async function copyCommand(command) {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(command.textContent);
      return true;
    } catch {
      // Some browsers block the async clipboard on insecure or embedded pages.
    }
  }
  selectCommand(command);
  try {
    if (document.execCommand('copy')) {
      window.getSelection()?.removeAllRanges();
      return true;
    }
  } catch {
    // Preserve the selection so the user can copy it manually.
  }
  return false;
}

for (const button of document.querySelectorAll('button[data-copy]')) {
  const command = document.getElementById(button.dataset.copy);
  if (!command) continue;
  button.hidden = false;
  button.addEventListener('click', async () => {
    const copied = await copyCommand(command);
    status.textContent = '';
    const message = copied ? 'Command copied.' : 'Command selected. Use your keyboard or browser menu to copy.';
    requestAnimationFrame(() => { status.textContent = message; });
    button.textContent = copied ? 'Copied' : 'Selected';
    window.clearTimeout(resetTimers.get(button));
    resetTimers.set(button, window.setTimeout(() => {
      button.textContent = 'Copy';
    }, 2200));
  });
}

// Turn the stacked install commands into tabs, preselecting the visitor's system.
const install = document.getElementById('install');
const tablist = install?.querySelector('.install-tabs');
if (install && tablist) {
  const tabs = [...tablist.querySelectorAll('button')];
  const panels = tabs.map((tab) => document.getElementById(tab.getAttribute('aria-controls')));
  const select = (index, focus) => {
    tabs.forEach((tab, i) => {
      const selected = i === index;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      panels[i].hidden = !selected;
    });
    if (focus) tabs[index].focus();
  };
  tablist.setAttribute('role', 'tablist');
  tabs.forEach((tab, i) => {
    tab.setAttribute('role', 'tab');
    panels[i].setAttribute('role', 'tabpanel');
    panels[i].setAttribute('aria-labelledby', tab.id);
    tab.addEventListener('click', () => select(i, false));
    tab.addEventListener('keydown', (event) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (step) {
        event.preventDefault();
        select((i + step + tabs.length) % tabs.length, true);
      } else if (event.key === 'Home' || event.key === 'End') {
        event.preventDefault();
        select(event.key === 'Home' ? 0 : tabs.length - 1, true);
      }
    });
  });
  const platform = navigator.userAgentData?.platform || navigator.platform || '';
  select(/^win/i.test(platform) ? 1 : 0, false);
  install.classList.add('tabbed');
  tablist.hidden = false;
}

// The checker: one photo to the hosted endpoint, sent as the original file.
const demo = document.getElementById('demo');
// Each Google service permits one exact browser origin. Keep the GitHub Pages
// endpoints for existing visits, including receipts bound to that origin.
const branded = location.origin === 'https://tintype.ai';
const publicWebsite = branded || location.origin === 'https://cheesejaguar.github.io';
const endpoint = branded ? demo?.dataset.brandedEndpoint : demo?.dataset.endpoint;
const misses = branded ? demo?.dataset.brandedMisses : demo?.dataset.misses;
if (endpoint) {
  const maxBytes = Number(demo.dataset.maxBytes);
  const consentVersion = demo.dataset.consent;
  const $ = (id) => document.getElementById(id);
  const frame = $('frame');
  const form = $('demo-form');
  const input = $('demo-file');
  const print = $('frame-print');
  // The photo's place in the frame; it has no picture until one is chosen.
  const preview = Object.assign(document.createElement('img'), {
    className: 'frame-photo', id: 'demo-preview', alt: 'The photo you chose', decoding: 'async',
  });
  print.querySelector('.frame-caption').after(preview);
  const caption = $('frame-caption');
  preview.addEventListener('load', () => {
    caption.textContent = `Your photo · ${preview.naturalWidth} × ${preview.naturalHeight}`;
  });
  const wait = $('demo-wait');
  const result = $('demo-result');
  const again = $('demo-again');
  const verdict = $('demo-verdict');
  const gauge = $('demo-gauge');
  const demoStatus = $('demo-status');
  const remaining = $('demo-remaining');
  const announce = $('demo-announce');
  const feedback = $('feedback');
  const feedbackStatus = $('feedback-status');
  const types = ['image/jpeg', 'image/png', 'image/webp'];

  const request = { credentials: 'omit', cache: 'no-store', referrerPolicy: 'no-referrer', redirect: 'error' };
  let current = null;
  let previewUrl = null;

  // The checker and the optional feedback API are separate services.
  // Ordinary scans never wait for configuration, receipts or a health check.
  const fetchTimed = async (url, options = {}, timeout = 10000) => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeout);
    try {
      const response = await fetch(url, { ...request, ...options, signal: controller.signal });
      const data = response.status === 204 ? null : await response.json().catch(() => null);
      return { response, data };
    } finally {
      clearTimeout(timer);
    }
  };
  const postJSON = (url, body) => fetchTimed(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }, 30000);

  // Older checker builds report the version only in /health.
  const health = () => fetchTimed(new URL('/health', endpoint))
    .then(({ response, data }) => response.ok ? data?.version : null)
    .catch(() => null);
  let woke = Date.now();
  let version = health();
  const wake = () => {
    if (Date.now() - woke < 600000) return;
    woke = Date.now();
    version = health();
  };
  // On an idle tab, overlap a cold start with navigating to the checker
  // and choosing a file. Only /health runs until a photo is selected.
  for (const link of document.querySelectorAll('a[href="#try"]')) {
    link.addEventListener('pointerenter', wake);
    link.addEventListener('focus', wake);
    link.addEventListener('click', wake);
  }
  frame.addEventListener('pointerenter', wake);
  input.addEventListener('focus', wake);
  input.addEventListener('click', wake);
  frame.addEventListener('dragenter', wake);
  const say = (text, link) => {
    demoStatus.textContent = text;
    if (link) {
      demoStatus.append(' ');
      const a = document.createElement('a');
      // The checker also has a page of its own, without the install section.
      a.href = document.getElementById('install') ? '#install' : './#install';
      a.textContent = link;
      demoStatus.append(a);
    }
  };
  const localTime = (seconds) => new Date(Date.now() + seconds * 1000)
    .toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  const minutes = (seconds) => {
    const m = Math.max(1, Math.ceil(seconds / 60));
    return m < 60 ? `${m} minute${m === 1 ? '' : 's'}` : `${Math.round(m / 6) / 10} hours`;
  };
  const longDate = (day) => new Date(`${day}T00:00:00Z`)
    .toLocaleDateString([], { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  // `"ip-short";r=4;t=600, ...` into { 'ip-short': { r: 4, t: 600 }, ... }.
  const fields = (value) => {
    const out = {};
    for (const [, name, params] of (value || '').matchAll(/"([^"]+)"((?:;[a-z]+=\d+)*)/g)) {
      out[name] = Object.fromEntries([...params.matchAll(/;([a-z]+)=(\d+)/g)].map(([, k, v]) => [k, Number(v)]));
    }
    return out;
  };
  const showRemaining = (headers) => {
    const now = fields(headers.get('RateLimit'));
    const policy = fields(headers.get('RateLimit-Policy'));
    const short = now['ip-short'];
    const daily = now['ip-daily'];
    if (!short || !daily) return;
    const window = Math.round((policy['ip-short']?.w || 600) / 60);
    let text = `${short.r} of ${policy['ip-short']?.q ?? '?'} photos left in this ${window}-minute window · ${daily.r} of ${policy['ip-daily']?.q ?? '?'} left today.`;
    if (daily.r === 0) text += ` Your daily allowance starts again at midnight UTC (${localTime(daily.t)} your time).`;
    else if (short.r === 0) text += ` Your next photo can go in ${minutes(short.t)}, at ${localTime(short.t)}.`;
    remaining.textContent = text;
  };


  // A distinct key per image avoids overwriting another tab's receipt.
  // Deletion remains available even if all new reports are paused.
  const receiptPrefix = 'tintype.misses.receipt.';
  const legacyKey = 'tintype.receipts';
  const readLocal = (key) => {
    try {
      return JSON.parse(localStorage.getItem(key));
    } catch {
      return null;
    }
  };
  const legacyReceipts = () => {
    const stored = readLocal(legacyKey);
    return Array.isArray(stored) ? stored : [];
  };
  const receipts = () => {
    const all = legacyReceipts()
      .filter((r) => /^\d{8}-[0-9a-f]{32}$/.test(r?.id) && /^[0-9a-f]{32}$/.test(r.token))
      .map((r) => ({ ...r, legacy: true }));
    try {
      for (const key of Object.keys(localStorage)) {
        if (!key.startsWith(receiptPrefix)) continue;
        const id = key.slice(receiptPrefix.length);
        const saved = readLocal(key);
        if (/^[0-9a-f]{32}$/.test(id) && /^[0-9a-f]{64}$/.test(saved?.token)) {
          all.push({ id, day: saved.day, token: saved.token });
        }
      }
    } catch { /* Storage may be restricted. No image can be sent in that case. */ }
    return all.sort((a, b) => String(b.day).localeCompare(String(a.day)));
  };
  const saveReceipt = (id, token) => {
    const key = receiptPrefix + id;
    const day = new Date().toISOString().slice(0, 10);
    try {
      localStorage.setItem(key, JSON.stringify({ day, token }));
      return readLocal(key)?.token === token;
    } catch {
      return false;
    }
  };
  const removeImage = async ({ id, token, legacy }) => {
    try {
      if (legacy) {
        const url = new URL('/v1/contributions/' + id + '/delete', endpoint);
        const { response, data } = await postJSON(url, { token });
        if (!(response.ok && data?.deleted === true) &&
            !(response.status === 404 && data?.error?.code === 'not_found')) return false;
        localStorage.setItem(legacyKey, JSON.stringify(legacyReceipts().filter((r) => r?.id !== id)));
      } else {
        if (!misses) return false;
        const { response } = await postJSON(misses + '/' + id + '/delete', { token });
        if (response.status !== 204) return false;
        localStorage.removeItem(receiptPrefix + id);
      }
      return true;
    } catch {
      return false;
    }
  };
  let removing = false;
  const showReceipts = () => {
    const all = receipts();
    $('receipts').hidden = !all.length && !$('receipts-status').textContent;
    $('receipts-empty').hidden = all.length > 0;
    $('receipts-clear').hidden = all.length < 2;
    $('receipts-clear').disabled = removing;
    $('receipts-list').replaceChildren(...all.map((receipt) => {
      const item = document.createElement('li');
      const text = document.createElement('span');
      const title = (receipt.legacy ? 'Earlier crop' : 'Image') + ' · ' + longDate(receipt.day) + ' · ' + receipt.id.slice(-8);
      text.textContent = title;
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'link-button';
      remove.textContent = 'Remove';
      remove.setAttribute('aria-label', 'Remove ' + title);
      remove.disabled = removing;
      remove.addEventListener('click', () => withdraw([receipt]));
      item.append(text, remove);
      return item;
    }));
  };
  const withdraw = async (selected) => {
    if (removing) return;
    removing = true;
    const message = $('receipts-status');
    message.textContent = 'Removing…';
    showReceipts();
    let failed = 0;
    for (const receipt of selected) if (!(await removeImage(receipt))) failed += 1;
    removing = false;
    message.textContent = failed ? 'Some images could not be removed. Your keys are still here. Please try again later.'
      : 'Removal confirmed. Withdrawn images are excluded from future training and testing.';
    showReceipts();
  };
  $('receipts-clear').addEventListener('click', () => withdraw(receipts()));
  $('contribute').addEventListener('toggle', showReceipts);
  window.addEventListener('storage', showReceipts);

  const show = (state) => {
    // A browser may still have the old GitHub Pages markup during rollout.
    const shareStatus = $('share-status');
    if (shareStatus) shareStatus.textContent = '';
    frame.dataset.state = state;
    form.hidden = state !== 'empty';
    print.hidden = state === 'empty';
    wait.hidden = state !== 'scoring';
    result.hidden = state !== 'result';
    again.hidden = state !== 'result';
    input.disabled = state === 'scoring';
  };
  // A lost response or a 503 can follow a counted scan. Only another
  // explicit photo selection should send the file again.
  const send = async (file) => {
    const body = new FormData();
    body.append('file', file, 'photo');
    return fetchTimed(endpoint, { method: 'POST', body, priority: 'high' }, 60000);
  };
  const explainFailure = (response, data) => {
    if (response.status === 429 && data?.error?.limit === 'global_daily') {
      const seconds = Number(response.headers.get('Retry-After')) || 0;
      say(`The checker is at capacity for today. It runs on a fixed hosting budget, so it scores a fixed number of photos per day across all visitors, and today's are used up. It starts again at midnight UTC (${localTime(seconds)} your time). To keep going,`, 'install Tintype and run it on your own computer.');
    } else if (response.status === 503) {
      say('The checker is busy. Choose the photo again in a minute, or', 'install Tintype to run it yourself.');
    } else if (typeof data?.error?.message === 'string' && data.error.message) {
      say(data.error.message.charAt(0).toUpperCase() + data.error.message.slice(1).replace(/([^.])$/, '$1.'));
    } else {
      say(`The checker could not score this photo (HTTP ${response.status}). Try again later.`);
    }
  };

  const check = async (file) => {
    show('scoring');
    const focusAtStart = document.activeElement;
    announce.textContent = '';
    remaining.textContent = '';
    say('');
    let response;
    let data;
    try {
      ({ response, data } = await send(file));
    } catch {
      say('We couldn’t get a result. This scan may still count toward your limit. Choose the photo again to retry, or', 'install Tintype to run it yourself.');
      show('empty');
      return;
    }
    showRemaining(response.headers);
    if (!response.ok) {
      explainFailure(response, data);
      show('empty');
      return;
    }
    // A missing verdict is never evidence that the detector found nothing.
    const score = data?.score;
    if (!Number.isFinite(score) || score < 0 || score > 1 ||
        data.verdict !== (score > 0.5 ? 'ai-generated' : 'likely-real')) {
      say('The checker couldn’t verify this result. Please try again.');
      show('empty');
      return;
    }
    const flagged = data.verdict === 'ai-generated';
    verdict.textContent = flagged ? 'Flagged: likely AI-generated' : 'No AI detected';
    verdict.classList.toggle('flagged', flagged);
    const rounded = score.toFixed(3);
    const displayScore = flagged && rounded === '0.500' ? 'just above 0.500' : rounded;
    $('demo-score').textContent = `Score ${displayScore} · photos above 0.500 are flagged`;
    const caution = flagged
      ? 'Resized, re-saved or screenshotted copies are harder to judge.'
      : 'Tintype can miss AI-generated images, especially after resizing or compression. This result doesn’t prove the image is real.';
    $('demo-explain').textContent = `${caution} In a blind test of 23,843 photos, Tintype flagged 1.2% of the real ones and missed 7.0% of the AI-generated ones.`;
    current = { file, data, prediction: flagged ? 'ai' : 'real', model: data.model_version ?? version };
    toggle.hidden = !misses;
    reportResponse.textContent = '';
    $('report-receipt').hidden = true;
    // The first visible frame must agree with the numeric score.
    gauge.style.setProperty('--score', String(score));
    show('result');
    announce.textContent = `${verdict.textContent}. Score ${displayScore}.`;
    // A slow upload can finish after the visitor has moved to another control.
    if (document.activeElement === focusAtStart || document.activeElement === document.body) {
      verdict.focus({ preventScroll: true });
    }
  };

  const choose = (file) => {
    if (!file || input.disabled) return;
    say('');
    if (file.size > maxBytes) {
      say(`This file is ${(file.size / 1e6).toFixed(1)} MB. The checker accepts photos up to ${maxBytes / 1e6} MB.`);
      return;
    }
    if (file.type && !types.includes(file.type)) {
      say('The checker accepts JPEG, PNG or WebP photos only.');
      return;
    }
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    caption.textContent = 'Your photo';
    current = null;
    closeReport();
    // Start sending the original file before the browser decodes its preview.
    check(file);
    preview.src = previewUrl;
    // Make room for the verdict on short screens while the picker closes.
    // A late response must never scroll a visitor back to the checker.
    if (matchMedia('(max-height: 48rem)').matches) frame.scrollIntoView({ block: 'start' });
  };
  input.addEventListener('change', () => {
    const file = input.files?.[0];
    input.value = '';
    choose(file);
  });
  again.addEventListener('click', () => input.click());
  // A photo dropped anywhere on the frame, in any state but scoring.
  let dragDepth = 0;
  frame.addEventListener('dragenter', (event) => {
    event.preventDefault();
    dragDepth += 1;
    frame.dataset.drag = '';
  });
  frame.addEventListener('dragover', (event) => event.preventDefault());
  frame.addEventListener('dragleave', () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (!dragDepth) delete frame.dataset.drag;
  });
  frame.addEventListener('drop', (event) => {
    event.preventDefault();
    dragDepth = 0;
    delete frame.dataset.drag;
    choose(event.dataTransfer?.files?.[0]);
  });

  const toggle = $('report-toggle');
  const reportResponse = $('report-response');
  const fieldsGroup = $('feedback-fields');
  const submit = $('feedback-submit');
  const include = $('feedback-image');
  const confirm = $('feedback-confirm');
  const generator = $('feedback-generator');
  const imageFree = $('feedback-description').textContent;
  const picked = () => feedback.querySelector('input[name="label"]:checked')?.value;
  const hex = (size) => Array.from(crypto.getRandomValues(new Uint8Array(size)),
    (value) => value.toString(16).padStart(2, '0')).join('');
  let report = null;
  const eligible = () => {
    const config = report?.config;
    const score = current?.data.score;
    const pixels = preview.naturalWidth * preview.naturalHeight;
    // Neither public website participates in the private iPhone photo pilot.
    return !publicWebsite && config?.feedback_enabled === true && config.images_enabled === true &&
      config.consent_version === consentVersion &&
      Number.isSafeInteger(config.max_bytes) && current.file.size <= config.max_bytes &&
      Number.isSafeInteger(config.max_pixels) && pixels > 0 && pixels <= config.max_pixels &&
      (score < 0.4 || score > 0.6) && picked() !== 'edited';
  };
  const updateReport = () => {
    if (!report) return;
    const label = picked();
    $('feedback-made').hidden = label !== 'ai';
    if (label !== 'ai') generator.value = '';
    $('feedback-include').hidden = !eligible();
    if ($('feedback-include').hidden) include.checked = false;
    if (!include.checked) confirm.checked = false;
    $('feedback-consent').hidden = !include.checked;
    $('feedback-description').textContent = include.checked
      ? 'This report includes your photo. Keep this browser’s site data to save your removal key.'
      : imageFree;
    submit.textContent = include.checked ? 'Send image and feedback' : 'Send feedback';
    submit.disabled = !report.ready || report.busy || !label || label === current.prediction ||
      (include.checked && !confirm.checked);
  };
  preview.addEventListener('load', updateReport);
  const closeReport = () => {
    report = null;
    feedback.hidden = true;
    feedback.reset();
    feedbackStatus.textContent = '';
    toggle.setAttribute('aria-expanded', 'false');
  };
  const cancelReport = () => {
    if (report?.busy) return;
    closeReport();
    toggle.focus();
  };
  $('feedback-cancel').addEventListener('click', cancelReport);
  feedback.addEventListener('change', updateReport);
  toggle.addEventListener('click', async () => {
    if (report) return cancelReport();
    if (!misses || !current || toggle.hidden) return;
    const session = {};
    report = session;
    for (const radio of feedback.querySelectorAll('input[name="label"]')) {
      // Offer only corrections to this prediction.
      radio.disabled = radio.value === current.prediction;
      radio.closest('label').hidden = radio.disabled;
    }
    updateReport();
    toggle.setAttribute('aria-expanded', 'true');
    feedback.hidden = false;
    $('feedback-title').focus();
    feedbackStatus.textContent = 'Checking feedback availability…';
    try {
      const [{ response, data }, model] = await Promise.all([
        fetchTimed(misses + '/config'), Promise.resolve(current.model).then((v) => v || health()),
      ]);
      if (report !== session) return;
      if (!response.ok || data?.feedback_enabled !== true ||
          typeof model !== 'string' || !/^\d+\.\d+\.\d+$/.test(model)) throw new Error();
      session.model = model;
      session.config = data;
      session.ready = true;
      feedbackStatus.textContent = '';
      updateReport();
    } catch {
      if (report === session) feedbackStatus.textContent = 'Feedback is unavailable. Close this form and try again later.';
    }
  });

  const sendError = (response) => {
    if (response.status === 429) {
      const wait = Number(response.headers.get('Retry-After'));
      return 'The daily report limit has been reached. Try again ' + (wait > 0 ? 'in ' + minutes(wait) : 'later') + '.';
    }
    if (response.status === 413) return 'The file is too large. You can send just your correction.';
    if (response.status === 400 || response.status === 415) return 'We couldn’t accept this report. Check your choices and try again.';
    return 'Feedback is temporarily unavailable. Try again later.';
  };
  const reportFields = (label) => {
    // Explicit allowlist. No file details, metadata, source URLs or free text.
    const { score, views, jpeg_quality, second_opinion, downsampled } = current.data;
    const fields = { platform: 'web', model: report.model, score, verdict: current.prediction, label };
    if (Number.isInteger(views) && views > 0 && views <= 64) fields.views = views;
    if (Number.isInteger(jpeg_quality) && jpeg_quality > 0 && jpeg_quality <= 100) fields.jpeg_quality = jpeg_quality;
    if (typeof second_opinion === 'boolean') fields.second_opinion = second_opinion;
    if (typeof downsampled === 'boolean') fields.downsampled = downsampled;
    if (label === 'ai' && generator.value) fields.generator = generator.value;
    return fields;
  };
  const setSending = (busy) => {
    report.busy = busy;
    input.disabled = again.disabled = toggle.disabled = fieldsGroup.disabled = busy;
    updateReport();
  };
  feedback.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!report?.ready || report.busy || feedback.hidden) return;
    const label = picked();
    const withImage = include.checked;
    if (!label || label === current.prediction || (withImage && (!eligible() || !confirm.checked))) return;
    const fields = reportFields(label);
    const signature = JSON.stringify([fields, withImage]);
    // Reuse the same ID on transport failures. A changed answer is a new report.
    const retrying = current.attempt?.signature === signature;
    if (!retrying) {
      current.attempt = { signature, id: hex(16), token: withImage ? hex(32) : null };
    }
    const { id, token } = current.attempt;
    fields.id = id;
    setSending(true);
    feedbackStatus.textContent = 'Sending…';
    let accepted = false;
    try {
      let body;
      if (withImage) {
        // A tab may have been open for hours. Recheck the gate just before
        // attaching bytes. A paused pilot must never silently change consent.
        const latest = await fetchTimed(misses + '/config').catch(() => null);
        report.config = latest?.response.ok ? latest.data : null;
        if (!eligible()) {
          report.ready = report.config?.feedback_enabled === true;
          feedbackStatus.textContent = report.ready
            ? 'Image contributions are unavailable. You can still send just your correction.'
            : 'Feedback is unavailable. Close this form and try again later.';
          return;
        }
        if (!saveReceipt(id, token)) {
          feedbackStatus.textContent = 'This browser couldn’t save your removal key. Uncheck “Include my image” to send just your correction.';
          return;
        }
        Object.assign(fields, { token, consent_version: consentVersion, us_adult: true, creator: true, permission: true });
        body = new FormData();
        body.append('report', JSON.stringify(fields));
        body.append('image', current.file, 'photo');
      }
      const { response, data } = withImage
        ? await fetchTimed(misses, { method: 'POST', body }, 60000)
        : await postJSON(misses, fields);
      accepted = response.status === 202 && data?.id === id && data.received === true;
      if (!accepted) {
        feedbackStatus.textContent = sendError(response);
        if (withImage && !retrying && [400, 413, 415, 429].includes(response.status)) {
          // These responses are definitive rejections before admission.
          localStorage.removeItem(receiptPrefix + id);
          current.attempt = null;
        }
      }
    } catch {
      feedbackStatus.textContent = 'We couldn’t confirm delivery. Check your connection and try again.';
    } finally {
      setSending(false);
    }
    if (withImage) {
      showReceipts();
      $('report-receipt').hidden = !readLocal(receiptPrefix + id);
      if (!accepted && !$('report-receipt').hidden) {
        feedbackStatus.textContent += ' We saved a removal key under My contributions in case your image arrived.';
      }
    }
    if (accepted) {
      closeReport();
      toggle.hidden = true;
      reportResponse.textContent = withImage ? 'Thanks. We received your report and saved a removal key in this browser.'
        : 'Thank you. We received your correction without the image.';
      reportResponse.tabIndex = -1;
      reportResponse.focus();
    }
  });

  showReceipts();
  show('empty');
  say('');
}

// Share only a fixed invitation. A URL derived from location could contain
// referral parameters. The share payload never needs access to a scan.
const shareChecker = document.getElementById('share-checker');
if (shareChecker) {
  const shareStatus = document.getElementById('share-status');
  const url = shareChecker.dataset.url;
  if (!navigator.share) shareChecker.textContent = 'Copy checker link';
  shareChecker.hidden = false;
  shareChecker.addEventListener('click', async () => {
    shareStatus.textContent = '';
    try {
      if (navigator.share) {
        await navigator.share({ title: 'Tintype AI Image Detector', url });
      } else {
        await navigator.clipboard.writeText(url);
        shareStatus.textContent = 'Checker link copied.';
      }
    } catch (error) {
      if (error?.name !== 'AbortError') shareStatus.textContent = 'Copy this link to share the checker: ' + url;
    }
  });
}

// Keep links to the sample, API and contribution manager working when folded.
function revealSection() {
  const target = document.getElementById(location.hash.slice(1));
  const section = target?.closest('details.disclosure');
  if (section && !section.open) {
    section.open = true;
    target.scrollIntoView();
  }
}
window.addEventListener('hashchange', revealSection);
// Following the current fragment again doesn't fire hashchange.
document.addEventListener('click', event => {
  const link = event.target.closest('a[href^="#"]');
  if (link && link.hash === location.hash) revealSection();
});
revealSection();
