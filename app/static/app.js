const input = document.getElementById('input');
const length = document.getElementById('length');
const go = document.getElementById('go');
const errorBox = document.getElementById('error');
const result = document.getElementById('result');
const summaryEl = document.getElementById('summary');
const methodEl = document.getElementById('method');
const statsEl = document.getElementById('stats');
const copy = document.getElementById('copy');
const engineEl = document.getElementById('engine');

async function loadEngine() {
  try {
    const response = await fetch('/api/health');
    const body = await response.json();
    engineEl.textContent = `engine: ${body.engine}`;
  } catch {
    engineEl.textContent = 'engine: unreachable';
  }
}

async function summarise() {
  errorBox.hidden = true;
  go.disabled = true;
  go.textContent = 'Working…';
  try {
    const response = await fetch('/api/summarize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text: input.value,
        max_sentences: Number(length.value) || 3,
      }),
    });
    const body = await response.json();
    if (!response.ok) {
      throw new Error(body.detail?.[0]?.msg || body.detail || 'The server rejected that request');
    }
    summaryEl.textContent = body.summary;
    methodEl.textContent = body.method;
    statsEl.textContent = `${body.characters_in} → ${body.characters_out} chars · ${Math.round(body.compression * 100)}% of the original`;
    result.hidden = false;
  } catch (problem) {
    errorBox.textContent = problem.message;
    errorBox.hidden = false;
  } finally {
    go.disabled = false;
    go.textContent = 'Summarise';
  }
}

copy.addEventListener('click', async () => {
  await navigator.clipboard.writeText(summaryEl.textContent || '');
  copy.textContent = 'Copied';
  setTimeout(() => {
    copy.textContent = 'Copy summary';
  }, 1500);
});

go.addEventListener('click', summarise);
loadEngine();
