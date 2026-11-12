import assert from 'node:assert/strict';
import match from '../frontend/src/utils/catalogSearch.js';
const product = { name: 'Sơ mi Cotton', description: 'Đi làm', category: 'Áo sơ mi', style: 'Classic', tags: ['Công sở'] };
assert(match(product, 'SO MI'));
assert(match(product, 'cong so cotton'));
assert(match(product, 'di lam'));
assert(!match(product, 'giay'));
console.log('PASS: Vietnamese search with/without accents, multiple tokens, and no match.');
