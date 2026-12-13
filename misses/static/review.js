const form = document.querySelector('form');
if (form) {
  const approve = document.getElementById('approve');
  const reject = document.getElementById('reject');
  const evidence = document.getElementById('evidence');
  const checked = document.getElementById('checked');
  const image = document.querySelector('.viewer img');
  let busy = false;
  function refresh() {
    approve.disabled = busy || !checked.checked || !evidence.value || !image.naturalWidth;
    reject.disabled = busy;
  }
  async function decide(action) {
    if (busy || (action === 'approve' && approve.disabled)) return;
    busy = true;
    refresh();
    const body = action === 'approve' ? {action, checked: checked.checked, evidence: evidence.value} : {action};
    try {
      const response = await fetch('/decision/' + form.dataset.id, {
        method: 'POST', headers: {'X-Tintype-Review':'1', 'Content-Type':'application/json'},
        redirect:'error', body:JSON.stringify(body)
      });
      if (response.status !== 204) throw new Error();
      location.reload();
    } catch {
      document.getElementById('status').textContent = 'Couldn’t confirm the decision. Reload before continuing.';
    }
  }
  image.addEventListener('load', refresh);
  form.addEventListener('change', refresh);
  form.addEventListener('submit', event => {event.preventDefault(); decide('approve');});
  reject.addEventListener('click', () => decide('reject'));
  refresh();
}
