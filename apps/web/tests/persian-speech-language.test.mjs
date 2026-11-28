import assert from 'node:assert/strict';
import test from 'node:test';
import {persianSpeechLanguage} from '../src/persianSpeechLanguage.ts';

test('Persian conversation titles receive a speech language', () => {
  assert.equal(persianSpeechLanguage('اصلاح نمایش سفارش'), 'fa');
  assert.equal(persianSpeechLanguage('۲. پیگیری سفارش ORDER-123'), 'fa');
});

test('English, Arabic, Urdu and ambiguous shared text inherit the surrounding language', () => {
  for (const text of ['View task', 'Review سفارش', 'العربية', 'آپ کہاں ہیں؟', 'سلام', '123']) {
    assert.equal(persianSpeechLanguage(text), undefined, text);
  }
});
