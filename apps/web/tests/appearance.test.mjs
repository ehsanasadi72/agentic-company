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

import { readFileSync } from 'node:fs';

const tokenSource = readFileSync(new URL('../src/ui/tokens.css', import.meta.url), 'utf8');
function lightDark(name) {
  const match = tokenSource.match(new RegExp(`--${name}:light-dark\\((#[0-9a-f]{6}),(#[0-9a-f]{6})\\)`));
  assert.ok(match, `Missing paired semantic token ${name}`);
  return [match[1], match[2]];
}
function fixed(name) {
  const match = tokenSource.match(new RegExp(`--${name}:(#[0-9a-f]{6})[;\\n]`));
  assert.ok(match, `Missing fixed semantic token ${name}`);
  return match[1];
}
function luminance(hex) {
  const rgb = [1, 3, 5].map(index => parseInt(hex.slice(index, index + 2), 16) / 255)
    .map(value => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
  return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
}
function contrast(foreground, background) {
  const [light, dark] = [luminance(foreground), luminance(background)].sort((a, b) => b - a);
  return (light + 0.05) / (dark + 0.05);
}

test('light and dark semantic text, status, action and navigation colors meet WCAG AA contrast', () => {
  const page = lightDark('ux-page');
  const surface = lightDark('ux-surface');
  const text = lightDark('ux-text');
  const muted = lightDark('ux-muted');
  const accent = lightDark('ux-accent');
  const action = lightDark('ux-action');
  const leadAction = lightDark('ux-lead-action');
  const onLeadAction = lightDark('ux-on-lead-action');
  const navBackground = lightDark('ux-nav-background');
  const navInk = fixed('ux-nav-ink');
  const navMuted = fixed('ux-nav-muted');
  const semantic = ['ux-success','ux-warning','ux-danger','ux-info','ux-orange','ux-research'].map(lightDark);

  for (let theme = 0; theme < 2; theme++) {
    for (const [label, foreground, background] of [
      ['body text', text[theme], page[theme]], ['muted text', muted[theme], page[theme]],
      ['accent text', accent[theme], surface[theme]], ['primary action', '#ffffff', action[theme]],
      ['lead action label', onLeadAction[theme], leadAction[theme]],
      ['navigation text', navInk, navBackground[theme]], ['navigation muted text', navMuted, navBackground[theme]],
      ...semantic.map((pair, index) => [`semantic status ${index}`, pair[theme], page[theme]]),
    ]) {
      assert.ok(contrast(foreground, background) >= 4.5,
        `${label} in ${theme === 0 ? 'light' : 'dark'} theme has insufficient contrast: ${contrast(foreground, background).toFixed(2)}:1`);
    }
  }
});
