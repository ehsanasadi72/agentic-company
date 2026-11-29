import assert from 'node:assert/strict';
import test from 'node:test';
import {persianSpeechLanguage} from '../src/persianSpeechLanguage.ts';

const distinctiveLetters = String.fromCodePoint(0x067e, 0x0686, 0x0698);

test('Distinctive script characters receive the matching speech language', () => {
  assert.equal(persianSpeechLanguage(distinctiveLetters), 'fa');
  assert.equal(persianSpeechLanguage(`2. ${distinctiveLetters} ORDER-123`), 'fa');
});

test('English, Arabic, Urdu and ambiguous shared text inherit the surrounding language', () => {
  for (const text of ['View task', `Review ${distinctiveLetters}`, '\u0627\u0644', '\u067e\u0679', '123']) {
    assert.equal(persianSpeechLanguage(text), undefined, text);
  }
});
