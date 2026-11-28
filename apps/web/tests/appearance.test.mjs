import assert from 'node:assert/strict';
import test from 'node:test';

import { applyAppearance, readAppearance, saveAppearance } from '../src/ui/appearance.ts';

test('Appearance defaults to system and keeps explicit overrides', () => {
  const settings = new Map();
  const storage = () => ({
    getItem: key => settings.get(key) ?? null,
    setItem: (key, value) => settings.set(key, value),
  });

  assert.equal(readAppearance(storage), 'system');
  const root = { dataset: {} };
  for (const theme of ['dark', 'light', 'system']) {
    saveAppearance(storage, theme);
    applyAppearance(root, readAppearance(storage));
    assert.equal(root.dataset.appearance, theme);
  }
  assert.equal(readAppearance(() => ({ getItem: () => 'unsupported' })), 'system');
});

test('Appearance can change in the current tab when preferences are unavailable', () => {
  const restricted = () => { throw new Error('Storage disabled'); };
  assert.equal(readAppearance(restricted), 'system');
  assert.doesNotThrow(() => saveAppearance(restricted, 'light'));
  const root = { dataset: {} };
  applyAppearance(root, 'light');
  assert.equal(root.dataset.appearance, 'light');
});
