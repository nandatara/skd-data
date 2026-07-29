/**
 * Standalone script: builds mw_slp1_index.json from mw-0.json
 * Run: node scripts/build_slp1_index_mw.js
 */

const fs = require('fs');
const path = require('path');

// --- devanagariToSLP1 (copied from transliterate.js) ---
const DEV_TO_SLP1_FULL = {
  'अ':'a','आ':'A','इ':'i','ई':'I','उ':'u','ऊ':'U','ऋ':'f','ॠ':'RR',
  'ऌ':'lR','ॡ':'lRR','ए':'e','ऐ':'E','ओ':'o','औ':'O','क':'k','ख':'K',
  'ग':'g','घ':'G','ङ':'N','च':'c','छ':'C','ज':'j','झ':'J','ञ':'Y',
  'ट':'w','ठ':'W','ड':'q','ढ':'Q','ण':'R','त':'t','थ':'T','द':'d',
  'ध':'D','न':'n','प':'p','फ':'P','ब':'b','भ':'B','म':'m','य':'y',
  'र':'r','ल':'l','व':'v','श':'S','ष':'z','स':'s','ह':'h','ं':'M',
  'ः':'H','ँ':'~','्':''
};

function devanagariToSLP1(dev) {
  const matraMap = {
    'ा':'A','ि':'i','ी':'I','ु':'u','ू':'U','ृ':'f','ॄ':'RR',
    'ॢ':'lR','ॣ':'lRR','े':'e','ै':'E','ो':'o','ौ':'O'
  };
  const isConsonant = ch => ch.charCodeAt(0) >= 0x0915 && ch.charCodeAt(0) <= 0x0939;
  const isVowel = ch => 'अआइईउऊऋॠऌॡएऐओऔ'.includes(ch);

  let out = '';
  for (let i = 0; i < dev.length; i++) {
    const ch = dev[i];
    if (ch === '्') continue;
    if (matraMap[ch]) { out += matraMap[ch]; continue; }
    if (isVowel(ch)) { out += DEV_TO_SLP1_FULL[ch] || ''; continue; }
    if (isConsonant(ch)) {
      out += DEV_TO_SLP1_FULL[ch] || '';
      const next = dev[i + 1];
      if (!matraMap[next] && next !== '्' && !isVowel(next)) out += 'a';
      continue;
    }
    out += DEV_TO_SLP1_FULL[ch] || ch;
  }
  return out;
}

// --- Build index ---
const inputPath  = path.join(__dirname, '..', 'dictionaries', 'mw-0.json');
const outputPath = path.join(__dirname, '..', 'dictionaries', 'mw_slp1_index.json');

console.log('Reading mw-0.json...');
const raw = fs.readFileSync(inputPath, 'utf8');
const parsed = JSON.parse(raw);

// Read keys directly from data object
const words = parsed.data || parsed;
const devKeys = Object.keys(words);

console.log(`Found ${devKeys.length} Devanagari headwords`);

const slp1Index = {};
let skipped = 0;

for (const devKey of devKeys) {
  const slp1Key = devanagariToSLP1(devKey);
  if (slp1Key) {
    slp1Index[slp1Key] = devKey;
  } else {
    skipped++;
    console.warn(`Skipped (empty SLP1): "${devKey}"`);
  }
}

console.log(`Converted: ${Object.keys(slp1Index).length}`);
console.log(`Skipped:   ${skipped}`);

fs.writeFileSync(outputPath, JSON.stringify(slp1Index), 'utf8');
console.log(`Written to: ${outputPath}`);

const sizeKB = (fs.statSync(outputPath).size / 1024).toFixed(1);
console.log(`File size:  ${sizeKB} KB`);