// An illustrated magnifier. It samples the displayed painting only, never a visitor's file.
const illustration = document.querySelector('.illustration');
const painting = document.getElementById('kingfisher');
const lens = illustration.querySelector('.lens');
const pixels = lens.querySelector('canvas');
const context = pixels.getContext('2d');
const tip = document.querySelector('.lens-tip');

if (context) {
  // Points of interest in each composition: wing, eye, breast, bridge.
  const landscape = [[.801, .33], [.596, .432], [.693, .536], [.518, .865]];
  const portrait = [[.648, .632], [.247, .69], [.51, .739], [.51, .905]];
  let stops;
  let index = 0;
  let point;
  let drag;

  function move(x, y) {
    const { width, height } = painting.getBoundingClientRect();
    if (!width || !height || !painting.naturalWidth) return;
    const size = lens.offsetWidth;
    const clamp = (n, min, max) => Math.max(min, Math.min(n, max));
    // Keep the glass clear of the headline and links, even on tall tablets.
    const horizontal = stops === landscape;
    const left = horizontal && y < height * .81 ? width * .44 + size / 2 : size / 2;
    const top = horizontal ? size / 2 : height * .46 + size / 2;
    x = clamp(x, left, width - size / 2);
    y = clamp(y, top, height - size / 2);
    point = [x / width, y / height];
    // Move with a transform. Safari leaves slices of the rim behind when left and top change.
    lens.style.transform = `translate(${x - size / 2}px, ${y - size / 2}px)`;
    // Downsample the patch into a small mosaic, then let CSS enlarge each cell.
    const scaleX = painting.naturalWidth / width;
    const scaleY = painting.naturalHeight / height;
    const patch = size / 1.65;
    context.drawImage(painting, (x - patch / 2) * scaleX, (y - patch / 2) * scaleY,
      patch * scaleX, patch * scaleY, 0, 0, pixels.width, pixels.height);
  }

  function layout() {
    if (!painting.naturalWidth) return;
    const next = painting.naturalWidth > painting.naturalHeight ? landscape : portrait;
    if (next !== stops) {
      stops = next;
      index = 0;
      point = stops[index];
    }
    lens.hidden = tip.hidden = false;
    move(point[0] * painting.clientWidth, point[1] * painting.clientHeight);
  }

  painting.addEventListener('load', layout);
  new ResizeObserver(layout).observe(painting);
  layout();

  lens.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    const box = lens.getBoundingClientRect();
    drag = { id: event.pointerId, dx: event.clientX - box.left - box.width / 2,
      dy: event.clientY - box.top - box.height / 2, moved: false };
    lens.setPointerCapture(event.pointerId);
  });
  lens.addEventListener('pointermove', event => {
    if (event.pointerId !== drag?.id) return;
    const box = painting.getBoundingClientRect();
    const x = event.clientX - box.left - drag.dx;
    const y = event.clientY - box.top - drag.dy;
    if (!drag.moved && Math.hypot(x - point[0] * box.width, y - point[1] * box.height) < 4) return;
    drag.moved = true;
    move(x, y);
  });
  lens.addEventListener('lostpointercapture', () => { if (drag) drag.id = null; });
  lens.addEventListener('click', event => {
    if (!event.detail || !drag?.moved) {
      index = (index + 1) % stops.length;
      point = stops[index];
      layout();
    }
    drag = null;
  });
  illustration.addEventListener('click', event => {
    if (lens.hidden || lens.contains(event.target)) return;
    const box = painting.getBoundingClientRect();
    move(event.clientX - box.left, event.clientY - box.top);
  });
  lens.addEventListener('keydown', event => {
    const step = { ArrowLeft: [-1, 0], ArrowUp: [0, -1], ArrowRight: [1, 0], ArrowDown: [0, 1] }[event.key];
    if (!step) return;
    event.preventDefault();
    const distance = event.shiftKey ? 40 : 10;
    move(point[0] * painting.clientWidth + step[0] * distance, point[1] * painting.clientHeight + step[1] * distance);
  });
}
