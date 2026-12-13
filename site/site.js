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
// The server enforces every limit and decides what is kept; this page asks,
// explains and remembers the visitor's choice.
const demo = document.getElementById('demo');
if (demo?.dataset.endpoint) {
  const endpoint = demo.dataset.endpoint;
  const maxBytes = Number(demo.dataset.maxBytes);
  const consentVersion = demo.dataset.consent;
  const $ = (id) => document.getElementById(id);
  const frame = $('frame');
  const form = $('demo-form');
  const input = $('demo-file');
  const print = $('frame-print');
  // The photo's place in the frame; it has no picture until one is chosen.
  const preview = Object.assign(document.createElement('img'), { className: 'frame-photo', id: 'demo-preview', alt: 'The photo you chose' });
  print.querySelector('.frame-caption').after(preview);
  const caption = $('frame-caption');
  preview.addEventListener('load', () => {
    caption.textContent = `Your photo · ${preview.naturalWidth} × ${preview.naturalHeight}`;
  });
  const ask = $('ask');
  const wait = $('demo-wait');
  const result = $('demo-result');
  const again = $('demo-again');
  const verdict = $('demo-verdict');
  const gauge = $('demo-gauge');
  const demoStatus = $('demo-status');
  const remaining = $('demo-remaining');
  const announce = $('demo-announce');
  const kept = $('demo-kept');
  const keeping = $('demo-keeping');
  const feedback = $('feedback');
  const feedbackStatus = $('feedback-status');
  const types = ['image/jpeg', 'image/png', 'image/webp'];
  const request = { credentials: 'omit', cache: 'no-store', referrerPolicy: 'no-referrer' };

  // What this browser remembers: the answer to the contribute question and
  // the keys that remove kept crops. Nothing else, and nothing is sent
  // anywhere but back to the checker when a crop is labelled or removed.
  const memory = {};
  const recall = (key) => {
    try {
      return JSON.parse(localStorage.getItem(key)) ?? memory[key] ?? null;
    } catch {
      return memory[key] ?? null;
    }
  };
  const remember = (key, value) => {
    memory[key] = value;
    try {
      if (value === null) localStorage.removeItem(key);
      else localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch {
      return false;
    }
  };
  const CHOICE = 'tintype.contribute';
  const RECEIPTS = 'tintype.receipts';
  // 'yes', 'no', or null when the visitor has not been asked this consent.
  const choice = () => {
    const saved = recall(CHOICE);
    return saved?.consent === consentVersion && ['yes', 'no'].includes(saved.choice) ? saved.choice : null;
  };
  const receipts = () => (Array.isArray(recall(RECEIPTS)) ? recall(RECEIPTS) : []);

  let contributions = false; // whether the server stores contributed photos
  let pending = null; // the photo waiting on the contribute question
  let current = null; // { file, data, receipt } for the result on screen
  let previewUrl = null;

  // On load, one empty request asks the server whether it stores
  // contributions, and under which consent. It also starts a server that
  // has stopped since its last visitor, so the first photo is scored sooner.
  // It carries nothing and counts toward no limit.
  let woke = Date.now();
  const hello = fetch(new URL('/health', endpoint), request)
    .then((response) => response.json())
    .then((health) => {
      contributions = health?.demo?.contributions === true && health.demo.consent === consentVersion;
    })
    .catch(() => {})
    .finally(() => {
      showKeeping();
      showReceipts();
    });
  const known = Promise.race([hello, new Promise((resolve) => { setTimeout(resolve, 4000); })]);
  const wake = () => {
    if (Date.now() - woke < 600000) return;
    woke = Date.now();
    fetch(new URL('/health', endpoint), { ...request, mode: 'no-cors' }).catch(() => {});
  };
  input.addEventListener('click', wake);
  frame.addEventListener('dragenter', wake);

  const say = (text, link) => {
    demoStatus.textContent = text;
    if (link) {
      demoStatus.append(' ');
      const a = document.createElement('a');
      a.href = '#install';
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

  // empty → asking (once per consent) → scoring → result.
  const show = (state) => {
    frame.dataset.state = state;
    form.hidden = state !== 'empty';
    print.hidden = state === 'empty';
    ask.hidden = state !== 'asking';
    wait.hidden = state !== 'scoring';
    result.hidden = state !== 'result';
    again.hidden = state !== 'result' && state !== 'asking';
    input.disabled = state === 'scoring';
    if (state !== 'result') feedback.hidden = true;
  };

  const showKeeping = () => {
    keeping.hidden = !contributions || choice() === null;
    if (keeping.hidden) return;
    const on = choice() === 'yes';
    $('demo-keeping-text').textContent = on
      ? 'You are contributing: a crop of each photo you check is kept.'
      : 'You are not contributing: nothing you check is kept.';
    $('demo-keeping-change').textContent = on ? 'Stop contributing' : 'Ask me again';
  };
  $('demo-keeping-change').addEventListener('click', () => {
    // Stopping is one click; starting always goes back through the question.
    remember(CHOICE, choice() === 'yes' ? { choice: 'no', consent: consentVersion } : null);
    showKeeping();
    feedbackNote();
  });

  // The list of kept crops, with the key that removes each.
  const labels = { ai: 'AI-generated', real: 'a real photo', edited: 'a real photo, edited with AI', unsure: 'not sure' };
  const post = (path, body) => fetch(new URL(path, endpoint), {
    ...request,
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  // True once the crop is gone from the server (or was already).
  const removeCrop = async (receipt) => {
    try {
      const response = await post(`/v1/contributions/${receipt.id}/delete`, { token: receipt.token });
      if (!response.ok && response.status !== 404) return false;
    } catch {
      return false;
    }
    remember(RECEIPTS, receipts().filter((r) => r.id !== receipt.id));
    if (current?.receipt?.id === receipt.id) {
      current.receipt = null;
      showKept();
      feedbackNote();
    }
    return true;
  };
  const showReceipts = () => {
    const section = $('receipts');
    const all = receipts();
    $('contribute-off').hidden = contributions;
    section.hidden = !contributions && all.length === 0;
    $('receipts-empty').hidden = all.length > 0;
    $('receipts-clear').hidden = all.length < 2;
    const list = $('receipts-list');
    list.replaceChildren(...all.map((receipt) => {
      const item = document.createElement('li');
      const text = document.createElement('span');
      const when = document.createElement('time');
      when.dateTime = receipt.day;
      when.textContent = longDate(receipt.day);
      text.append(when, ` · ${receipt.flagged ? 'flagged' : 'not flagged'}${receipt.label ? ` · you said ${labels[receipt.label] ?? receipt.label}` : ''} · kept until ${longDate(receipt.expires)}`);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'link-button';
      remove.textContent = 'Remove';
      remove.setAttribute('aria-label', `Remove the crop kept on ${longDate(receipt.day)}`);
      remove.addEventListener('click', async () => {
        remove.disabled = true;
        const gone = await removeCrop(receipt);
        $('receipts-status').textContent = gone ? 'Crop removed.' : 'The crop could not be removed just now. Try again in a minute.';
        showReceipts();
      });
      item.append(text, remove);
      return item;
    }));
  };
  $('receipts-clear').addEventListener('click', async () => {
    const button = $('receipts-clear');
    button.disabled = true;
    let failed = 0;
    for (const receipt of receipts()) if (!(await removeCrop(receipt))) failed += 1;
    button.disabled = false;
    $('receipts-status').textContent = failed ? `${failed} could not be removed just now. Try again in a minute.` : 'All crops removed.';
    showReceipts();
  });

  const showKept = () => {
    const receipt = current?.receipt;
    kept.hidden = !contributions;
    $('demo-remove').hidden = !receipt;
    $('demo-kept-text').textContent = receipt
      ? `A crop of this photo is kept until ${longDate(receipt.expires)} to help train Tintype, then deleted.`
      : 'This photo was not kept.';
  };
  $('demo-remove').addEventListener('click', async () => {
    const button = $('demo-remove');
    button.disabled = true;
    const gone = await removeCrop(current.receipt);
    button.disabled = false;
    if (!gone) $('demo-kept-text').textContent = 'The crop could not be removed just now. Try again in a minute.';
    showReceipts();
  });

  // Send one photo. `consent` asks the server to keep a crop of it.
  const send = async (file, consent) => {
    // The file goes as it is: no resizing or re-encoding, which would change
    // what the detector reads. Its name stays here.
    const body = new FormData();
    body.append('file', file, 'photo');
    if (consent) body.append('consent', consentVersion);
    const response = await fetch(endpoint, { ...request, method: 'POST', body });
    showRemaining(response.headers);
    let data = null;
    try { data = await response.json(); } catch { /* not JSON */ }
    return { response, data };
  };
  const keep = (data) => {
    const stored = data?.contribution;
    if (!stored?.stored) return null;
    const receipt = {
      id: stored.id,
      token: stored.token,
      day: `${stored.id.slice(0, 4)}-${stored.id.slice(4, 6)}-${stored.id.slice(6, 8)}`,
      expires: stored.expires,
      flagged: data.verdict === 'ai-generated',
    };
    remember(RECEIPTS, [receipt, ...receipts()].slice(0, 500));
    return receipt;
  };
  const explainFailure = (response, data) => {
    if (response.status === 429 && data?.error?.limit === 'global_daily') {
      const seconds = Number(response.headers.get('Retry-After')) || 0;
      say(`The checker is at capacity for today. It runs on a fixed hosting budget, so it scores a fixed number of photos per day across all visitors, and today's are used up. It starts again at midnight UTC (${localTime(seconds)} your time). To keep going,`, 'install Tintype and run it on your own computer.');
    } else if (data?.error?.message) {
      say(data.error.message.charAt(0).toUpperCase() + data.error.message.slice(1).replace(/([^.])$/, '$1.'));
    } else {
      say(`The checker could not score this photo (HTTP ${response.status}). Try again later.`);
    }
  };

  const check = async (file, consent) => {
    show('scoring');
    say('');
    let response;
    let data;
    try {
      ({ response, data } = await send(file, consent));
    } catch {
      say('The checker is busy or could not be reached. Try again in a minute, or', 'install Tintype to run it yourself.');
      show('empty');
      return;
    }
    if (!(response.ok && typeof data?.score === 'number')) {
      explainFailure(response, data);
      show('empty');
      return;
    }
    current = { file, data, receipt: keep(data) };
    const flagged = data.verdict === 'ai-generated';
    verdict.textContent = flagged ? 'Flagged: likely AI-generated' : 'Not flagged: likely real';
    verdict.classList.toggle('flagged', flagged);
    $('demo-score').textContent = `Score ${data.score.toFixed(3)} · photos above 0.500 are flagged`;
    $('demo-explain').textContent = 'At this setting, Tintype flagged 1.2% of real photos and missed 6.6% of AI-generated ones on its ninth photo batch. Resized, re-saved or screenshotted copies are harder to judge.';
    showKept();
    showReceipts();
    gauge.style.setProperty('--score', '0');
    show('result');
    // The mark travels from zero to the score as the photo comes up.
    requestAnimationFrame(() => requestAnimationFrame(() => gauge.style.setProperty('--score', String(Math.min(1, Math.max(0, data.score))))));
    announce.textContent = `${verdict.textContent}. Score ${data.score.toFixed(3)}.`;
    if (contributions) {
      feedback.reset();
      feedbackChanged();
      $('feedback-lead').textContent = flagged
        ? 'Tintype flagged it. If you know better, or know it is right, say so.'
        : 'Tintype did not flag it. If you know better, or know it is right, say so.';
      feedbackStatus.textContent = '';
      feedback.hidden = false;
    }
    verdict.focus({ preventScroll: true });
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
    preview.src = previewUrl;
    caption.textContent = 'Your photo';
    current = null;
    if (contributions && choice() === null) {
      // Asked once, before the first photo goes anywhere.
      pending = file;
      show('asking');
      $('ask-title').focus({ preventScroll: true });
    } else {
      check(file, contributions && choice() === 'yes');
    }
  };
  const answer = (yes) => {
    const saved = remember(CHOICE, { choice: yes ? 'yes' : 'no', consent: consentVersion });
    if (!saved && yes) say('Your browser is not saving your choice or the keys that remove kept crops. Remove this crop before you leave the page if you change your mind.');
    showKeeping();
    const file = pending;
    pending = null;
    if (file) check(file, yes);
  };
  $('ask-yes').addEventListener('click', () => answer(true));
  $('ask-no').addEventListener('click', () => answer(false));

  // A photo chosen before the server has said whether it stores
  // contributions waits for the answer (four seconds at most), so that the
  // contribute question is not skipped. Without an answer nothing is kept.
  const chooseWhenKnown = (file) => known.then(() => choose(file));
  input.addEventListener('change', () => {
    const file = input.files?.[0];
    input.value = '';
    chooseWhenKnown(file);
  });
  again.addEventListener('click', () => {
    pending = null;
    input.click();
  });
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
    chooseWhenKnown(event.dataTransfer?.files?.[0]);
  });

  // Feedback: what the picture is, how the visitor knows, and what made it.
  const picked = (name) => feedback.querySelector(`input[name="${name}"]:checked`)?.value ?? null;
  const feedbackNote = () => {
    const unkept = Boolean(current) && !current.receipt;
    $('feedback-note').hidden = !unkept;
    $('feedback-submit').textContent = unkept ? 'Keep a crop and send my answer' : 'Send answer';
  };
  const feedbackChanged = () => {
    const label = picked('label');
    const generated = label === 'ai' || label === 'edited';
    $('feedback-basis').hidden = !label || label === 'unsure';
    $('feedback-made').hidden = !generated;
    const other = generated && $('feedback-generator').value === 'other';
    for (const id of ['feedback-name', 'feedback-name-label', 'feedback-name-hint']) $(id).hidden = !other;
    $('feedback-submit').disabled = !label;
    feedbackNote();
  };
  feedback.addEventListener('change', feedbackChanged);
  feedback.addEventListener('submit', async (event) => {
    event.preventDefault();
    const label = picked('label');
    if (!label || !current) return;
    const name = $('feedback-name');
    if (!name.hidden && !name.checkValidity()) {
      name.reportValidity();
      return;
    }
    const submit = $('feedback-submit');
    submit.disabled = true;
    feedbackStatus.textContent = 'Sending…';
    const fail = (text) => {
      feedbackStatus.textContent = text;
      submit.disabled = false;
    };
    try {
      if (!current.receipt) {
        // The visitor chose, for this one photo, to send it with the answer.
        const { response, data } = await send(current.file, true);
        current.receipt = response.ok ? keep(data) : null;
        if (!current.receipt) {
          return fail(response.status === 429
            ? 'You have used your allowance for now, so the photo could not be sent with your answer. Try again later.'
            : 'The photo could not be kept, so your answer was not sent.');
        }
        showKept();
      }
      const generated = label === 'ai' || label === 'edited';
      const generator = generated ? $('feedback-generator').value || null : null;
      const response = await post(`/v1/contributions/${current.receipt.id}/feedback`, {
        token: current.receipt.token,
        label,
        basis: label === 'unsure' ? null : picked('basis'),
        generator,
        generator_name: generator === 'other' ? name.value.trim() || null : null,
      });
      if (!response.ok) return fail('Your answer could not be saved just now. Try again in a minute.');
    } catch {
      return fail('The checker could not be reached. Try again in a minute.');
    }
    remember(RECEIPTS, receipts().map((r) => (r.id === current.receipt.id ? { ...r, label } : r)));
    showReceipts();
    feedbackNote();
    feedbackStatus.textContent = 'Thank you. Your answer was saved with the crop. You can change it and send again.';
    submit.disabled = false;
  });

  show('empty');
  say('');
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
