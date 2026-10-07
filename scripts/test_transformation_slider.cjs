const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const ARTIFACT_DIR = 'C:\\Users\\DELL\\.gemini\\antigravity-ide\\brain\\66417ed3-b4f8-4703-80c5-5debcecac35b';
const edgePath = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function run() {
  console.log('--- Launching Edge for Transformation Slider Final Capture ---');
  const proc = spawn(edgePath, [
    '--headless=new',
    '--disable-gpu',
    '--remote-debugging-port=9254',
    '--window-size=1440,1200',
    'http://127.0.0.1:5173/',
  ]);

  let wsUrl = null;
  for (let i = 0; i < 40; i++) {
    await sleep(400);
    try {
      const res = await fetch('http://127.0.0.1:9254/json/list');
      const list = await res.json();
      const page = list.find((p) => p.type === 'page' && p.url.includes('5173'));
      if (page && page.webSocketDebuggerUrl) {
        wsUrl = page.webSocketDebuggerUrl;
        break;
      }
    } catch {}
  }

  if (!wsUrl) {
    console.error('Failed to connect to Edge CDP on 9254');
    proc.kill();
    process.exit(1);
  }

  const ws = new WebSocket(wsUrl);
  await new Promise((resolve) => {
    ws.onopen = resolve;
  });

  let msgId = 1;
  const send = (method, params = {}) => {
    return new Promise((resolve, reject) => {
      const id = msgId++;
      const timeout = setTimeout(() => reject(new Error(`Timeout on ${method}`)), 20000);
      const handler = (event) => {
        const data = JSON.parse(event.data);
        if (data.id === id) {
          clearTimeout(timeout);
          ws.removeEventListener('message', handler);
          if (data.error) reject(data.error);
          else resolve(data.result);
        }
      };
      ws.addEventListener('message', handler);
      ws.send(JSON.stringify({ id, method, params }));
    });
  };

  const consoleErrors = [];
  ws.addEventListener('message', (event) => {
    try {
      const data = JSON.parse(event.data);
      if (data.method === 'Runtime.consoleAPICalled') {
        const type = data.params.type;
        const text = data.params.args.map((a) => a.value || a.description || '').join(' ');
        if (type === 'error') {
          consoleErrors.push(text);
          console.error('[BROWSER ERROR]', text);
        }
      }
    } catch {}
  });

  await send('Runtime.enable');
  await send('Page.enable');

  const capture = async (name) => {
    const res = await send('Page.captureScreenshot', { format: 'png' });
    const buffer = Buffer.from(res.data, 'base64');
    const outPath = path.join(ARTIFACT_DIR, name);
    fs.writeFileSync(outPath, buffer);
    console.log(`[CAPTURED] ${name} (${buffer.length} bytes)`);
  };

  const evaluate = async (expression) => {
    return await send('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
  };

  console.log('1. Page loaded, scrolling to Visible Transformation section...');
  await sleep(2500);

  // Position exactly centered on Visible Transformation section
  await evaluate(`
    const heading = Array.from(document.querySelectorAll('h3')).find(h => h.textContent.includes('Visible Transformation'));
    if (heading) {
      const rect = heading.getBoundingClientRect();
      const targetScroll = window.scrollY + rect.top - 200;
      window.scrollTo({ top: targetScroll, behavior: 'instant' });
    }
  `);

  await sleep(1800);
  console.log('2. Capturing Visible Transformation section...');
  await capture('visible_transformation_section.png');

  console.log('\n======================================================');
  console.log('  CAPTURE COMPLETED');
  console.log(`  Console Errors: ${consoleErrors.length}`);
  if (consoleErrors.length > 0) {
    consoleErrors.forEach((e) => console.error('  ! ' + e));
  } else {
    console.log('  ✔ ZERO console errors recorded during test!');
  }
  console.log('======================================================\n');

  proc.kill();
  process.exit(0);
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
