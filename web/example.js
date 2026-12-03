// Writes docs/praise.html: the PatchPraise example for Helldivers 2, from the same local data as
// PatchPulse's example (data/553850_reviews.jsonl and the hand-checked data/553850_patches.csv).
// Run from the repo root: node web/example.js
const fs = require('fs');
const path = require('path');
const pulse = require('./pulse.js');

const root = path.join(__dirname, '..');
const reviews = fs.readFileSync(path.join(root, 'data/553850_reviews.jsonl'), 'utf8').trim().split('\n').map(JSON.parse);
// date,title rows; a title may be quoted and contain commas.
const patches = fs.readFileSync(path.join(root, 'data/553850_patches.csv'), 'utf8').trim().split('\n').slice(1).map((line) => {
  const i = line.indexOf(',');
  return [line.slice(0, i), line.slice(i + 1).replace(/^"|"$/g, '').replace(/""/g, '"')];
});

const data = pulse.buildPraise(553850, 'Helldivers 2', reviews, patches, '');
data.copy.sibling = ['See what players complained about', 'https://namuduri.com/patchpulse/'];
const page = fs.readFileSync(path.join(root, 'dashboard.html'), 'utf8');
const home = '<a class="home" href="https://namuduri.com/patchpraise/check/">Check another game</a>';
fs.writeFileSync(path.join(root, 'docs/praise.html'), pulse.fillTemplate(page, data, home));
console.log(`Wrote docs/praise.html: ${data.spikes.length} flags`);
for (const s of data.spikes) console.log(`  ${s.kind} ${s.what}: ${s.share}% (was ${s.base}%), patch ${s.patches || 'none'}`);
