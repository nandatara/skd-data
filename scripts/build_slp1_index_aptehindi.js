const fs = require('fs');
const path = require('path');

// devanagariToSLP1 function (same as before)
const DEV_TO_SLP1_FULL = {'अ':'a','आ':'A','इ':'i','ई':'I','उ':'u','ऊ':'U','ऋ':'f','ॠ':'RR','ऌ':'lR','ॡ':'lRR','ए':'e','ऐ':'E','ओ':'o','औ':'O','क':'k','ख':'K','ग':'g','घ':'G','ङ':'N','च':'c','छ':'C','ज':'j','झ':'J','ञ':'Y','ट':'w','ठ':'W','ड':'q','ढ':'Q','ण':'R','त':'t','थ':'T','द':'d','ध':'D','न':'n','प':'p','फ':'P','ब':'b','भ':'B','म':'m','य':'y','र':'r','ल':'l','व':'v','श':'S','ष':'z','स':'s','ह':'h','ं':'M','ः':'H','ँ':'~','्':''};

function devanagariToSLP1(dev) {
  const matraMap = {'ा':'A','ि':'i','ी':'I','ु':'u','ू':'U','ृ':'f','ॄ':'RR','ॢ':'lR','ॣ':'lRR','े':'e','ै':'E','ो':'o','ौ':'O'};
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
      if (!matraMap[next] && next !== '্' && !isVowel(next)) out += 'a';
      continue;
    }
    out += DEV_TO_SLP1_FULL[ch] || ch;
  }
  return out;
}

// Single file path
const inputPath = path.join(__dirname, '..', 'dictionaries', 'aptehindi.json');
const outputPath = path.join(__dirname, '..', 'dictionaries', 'aptehindi_slp1_index.json');

console.log('Reading aptehindi.json...');
const raw = fs.readFileSync(inputPath, 'utf8');
const data = JSON.parse(raw);

const words = data.data.words;
const devKeys = Object.keys(words);

console.log(`Found ${devKeys.length} Devanagari headwords`);

const slp1Index = {};
for (const devKey of devKeys) {
  slp1Index[devanagariToSLP1(devKey)] = devKey;
}

fs.writeFileSync(outputPath, JSON.stringify(slp1Index, null, 0), 'utf8');
console.log(`Written to: ${outputPath}`);

const sizeKB = (fs.statSync(outputPath).size / 1024).toFixed(1);
console.log(`File size: ${sizeKB} KB`);