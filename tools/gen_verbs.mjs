// Conjugate every root of the Dhātupāṭha in Calculator+ (apl/sanskrit/Dhatu.apln) in ten lakāras, both padas where the root has them.
// Usage: node tools/gen_verbs.mjs <path to the Calculator+ repo>   (about 30 minutes; resumes where it stopped)
// Writes one JSON line per paradigm to tools/verb_forms.jsonl: {ref, root, gana, lak, pada, cells: [[forms] ×9]}
import { readFileSync, appendFileSync, existsSync } from 'node:fs';
import { pathToFileURL, fileURLToPath } from 'node:url';
const CALC = (process.argv[2] || '../mp15').replace(/\\/g, '/');
const imp = f => import(pathToFileURL(`${CALC}/js/apl/${f}`).href);
const { Interp } = await imp('interp.js'), { loadScript } = await imp('workspace.js'), { sys } = await imp('fn.js');
sys.IO = 0; sys.PP = 10;
const I = new Interp();
for (const f of ['Varna', 'Rules', 'Sandhi', 'Hal', 'Dhatu', 'Tinanta']) loadScript(I, '', readFileSync(`${CALC}/apl/sanskrit/${f}.apln`, 'utf8'));
const vec = expr => I.session(`⎕←⍕(⊂'|'),¨${expr}`).join(' ').split('|').slice(1).map(x => x.trim());
const REF = vec('Dhatu.REF'), ROOT = vec('Dhatu.ROOT'), GANA = I.session('⎕←Dhatu.GANA').join(' ').trim().split(/\s+/), PADA = I.session('⎕←Dhatu.PADA').join('').trim();
const OUT = fileURLToPath(new URL('./verb_forms.jsonl', import.meta.url)), done = new Set();
if (existsSync(OUT)) for (const l of readFileSync(OUT, 'utf8').split('\n')) if (l) { const o = JSON.parse(l); done.add(`${o.ref}|${o.lak}|${o.pada}`); }
const LAK = ['law', 'liw', 'luw', 'lfw', 'low', 'laN', 'viDiliN', 'ASIrliN', 'luN', 'lfN'];
console.log(REF.length, 'roots;', done.size, 'paradigms already done');
let n = 0, errs = 0; const t0 = Date.now();
for (let i = 0; i < REF.length; i++) {
  const padas = PADA[i] === 'U' ? ['P', 'A'] : [PADA[i]];
  for (const lak of LAK) for (const pada of padas) {
    const key = `${REF[i]}|${lak}|${pada}`; if (done.has(key)) continue;
    let cells;
    try { cells = vec(`,{0=≢⍵:⊂'-' ⋄ ⊃{⍺,'/',⍵}/⍵}¨Tinanta.Paradigm '${REF[i]}' '${lak}' '${pada}'`).map(c => (c === '-' ? [] : c.split('/'))); }
    catch (e) { errs++; cells = null; }
    appendFileSync(OUT, JSON.stringify({ ref: REF[i], root: ROOT[i], gana: +GANA[i], lak, pada, cells }) + '\n');
    n++;
  }
  if (i % 25 === 0) console.log(`${i}/${REF.length} roots, ${n} paradigms, ${errs} errors, ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}
console.log('done', n, 'paradigms', errs, 'errors', ((Date.now() - t0) / 1000).toFixed(0), 's');
