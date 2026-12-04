// Win7 smoke test for a patched node build. Exercises the subsystems most
// likely to touch post-Win7 APIs: futex/Atomics, threads, timers, fs, net,
// crypto, child_process, wasm, ICU.
const results = [];
function t(name, fn) {
  const t0 = Date.now();
  try {
    const r = fn();
    results.push(`OK   ${name} ${typeof r === 'string' ? '-> ' + r : ''} (${Date.now() - t0}ms)`);
  } catch (e) {
    results.push(`FAIL ${name}: ${e && e.message}`);
  }
}
async function ta(name, fn) {
  const t0 = Date.now();
  try {
    const r = await fn();
    results.push(`OK   ${name} ${typeof r === 'string' ? '-> ' + r : ''} (${Date.now() - t0}ms)`);
  } catch (e) {
    results.push(`FAIL ${name}: ${e && e.message}`);
  }
}

const vm = require('vm');
const os = require('os');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const zlib = require('zlib');
const { Worker } = require('worker_threads');

(async () => {
  console.log('version:', process.version, 'arch:', process.arch, 'platform:', process.platform);
  let hostname = 'n/a';
  try { hostname = os.hostname(); } catch (e) { hostname = 'ERR:' + e.code; }
  console.log('cpus:', os.cpus().length, 'mem:', (os.totalmem() / 1e9).toFixed(1) + 'GB', 'host:', hostname);

  t('jit-loop', () => { let s = 0; for (let i = 0; i < 3e7; i++) s += i % 7; return s; });
  t('vm-context', () => vm.runInNewContext('1+2'));
  t('json', () => JSON.parse(JSON.stringify({ a: [1, 2, 3] })).a.length);
  t('fs-write-read', () => {
    const p = path.join(process.env.TEMP || '.', 'nt_smoke.txt');
    fs.writeFileSync(p, 'hello win7');
    const v = fs.readFileSync(p, 'utf8');
    fs.unlinkSync(p);
    return v;
  });
  t('fs-recurse', () => { const p = path.join(process.env.TEMP || '.', 'nt_deep'); fs.mkdirSync(p + '/a/b/c', { recursive: true }); fs.rmSync(p, { recursive: true, force: true }); return 'ok'; });
  t('fs-realpath', () => fs.realpathSync.native(process.execPath).length);
  t('crypto-sha256', () => crypto.createHash('sha256').update('abc').digest('hex').slice(0, 16));
  t('crypto-random', () => crypto.randomBytes(16).length);
  t('crypto-pbkdf2', () => crypto.pbkdf2Sync('pw', 'salt', 1000, 32, 'sha256').length);
  t('zlib', () => zlib.gzipSync(Buffer.from('x'.repeat(10000))).length);
  t('timer-granularity', () => {
    const d = [];
    for (let i = 0; i < 5; i++) { const s = process.hrtime.bigint(); while (process.hrtime.bigint() - s < 1000000n); d.push(Number(process.hrtime.bigint() - s)); }
    return d.join(',');
  });
  t('atomics-wait', () => {
    const sab = new SharedArrayBuffer(4);
    const ia = new Int32Array(sab);
    setTimeout(() => { Atomics.store(ia, 0, 1); Atomics.notify(ia, 0); }, 100);
    const t0 = Date.now();
    const r = Atomics.wait(ia, 0, 0, 3000);
    return `${r} after ${Date.now() - t0}ms`;
  });
  t('wasm', () => {
    const mod = new WebAssembly.Module(Buffer.from('AGFzbQEAAAABBwFgAn9/AX8DAgEABwcBA2FkZAAACgkBBwAgACABags=', 'base64'));
    return new WebAssembly.Instance(mod).exports.add(2, 3);
  });
  t('intl', () => new Intl.DateTimeFormat('zh-CN', { dateStyle: 'full' }).format(new Date(0)).slice(0, 12));
  t('intl-collator', () => ['b', 'a'].sort(new Intl.Collator('en').compare).join(''));
  t('url', () => new URL('https://x.test/a?b=1').searchParams.get('b'));
  await ta('dns-lookup', () => new Promise((res, rej) => require('dns').lookup('localhost', (e, a) => e ? rej(e) : res(a))));
  await ta('net-loopback', () => new Promise((res, rej) => {
    const srv = require('net').createServer((c) => { c.end('pong'); });
    srv.listen(0, '127.0.0.1', () => {
      const c = require('net').connect(srv.address().port, '127.0.0.1');
      let d = '';
      c.on('data', (x) => d += x);
      c.on('end', () => { srv.close(); res(d); });
      c.on('error', rej);
    });
  }));
  await ta('child-process', () => new Promise((res, rej) => {
    const cp = require('child_process').spawn(process.execPath, ['-e', 'console.log("child:"+process.pid)']);
    let o = '';
    cp.stdout.on('data', (d) => o += d);
    cp.on('error', rej);
    cp.on('close', (code) => res(`code=${code} ${o.trim()}`));
  }));
  await ta('worker-thread', () => new Promise((res, rej) => {
    const w = new Worker('const {parentPort}=require("worker_threads"); parentPort.postMessage(6*7);', { eval: true });
    w.on('message', (m) => { w.terminate(); res('worker->' + m); });
    w.on('error', rej);
  }));
  await ta('worker-atomics', () => new Promise((res, rej) => {
    const sab = new SharedArrayBuffer(8);
    const w = new Worker(`const {workerData,parentPort}=require("worker_threads");
      const ia=new Int32Array(workerData); Atomics.store(ia,0,99); Atomics.notify(ia,0); parentPort.postMessage("done");`, { eval: true, workerData: sab });
    const ia = new Int32Array(sab);
    const r = Atomics.wait(ia, 0, 0, 5000);
    w.on('message', () => { w.terminate(); res(r + ' v=' + Atomics.load(ia, 0)); });
    w.on('error', rej);
  }));
  await ta('fetch-local-http', async () => {
    const http = require('http');
    const srv = http.createServer((q, s) => s.end('hi'));
    await new Promise((r) => srv.listen(0, '127.0.0.1', r));
    const r = await fetch(`http://127.0.0.1:${srv.address().port}/`);
    const txt = await r.text();
    srv.close();
    return txt;
  });
  await ta('tls-selfsigned', async () => {
    const tls = require('tls');
    const { key, cert } = (() => {
      const { execFileSync } = require('child_process');
      return { key: null, cert: null };
    })();
    // use node's own tls to check openssl linkage: create a secure context
    new tls.createSecureContext({});
    return 'securecontext-ok';
  });
  await ta('tls-connect-internet', async () => {
    const https = require('https');
    return new Promise((res, rej) => {
      const req = https.get('https://nodejs.org/dist/index.json', { timeout: 15000 }, (r) => { r.resume(); res('status ' + r.statusCode); });
      req.on('timeout', () => { req.destroy(new Error('timeout')); });
      req.on('error', rej);
    });
  });
  await ta('gc-pressure', async () => {
    const arr = [];
    for (let i = 0; i < 200; i++) arr.push(Buffer.alloc(1 << 20, i));
    await new Promise((r) => setTimeout(r, 50));
    return arr.length + 'MB';
  });
  console.log(results.join('\n'));
  const fails = results.filter((r) => r.startsWith('FAIL')).length;
  console.log(`SUMMARY ok=${results.length - fails} fail=${fails}`);
})();
