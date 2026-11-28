// Leave unmarked or ambiguous text in the surrounding language.
const persianLetters = /[پچژگکی]/u;
const urduLetters = /[ٹڈڑںھہےۓ]/u;

export function persianSpeechLanguage(text: string): 'fa' | undefined {
  const firstLetter = text.match(/\p{Letter}/u)?.[0];
  if (firstLetter && /\p{Script=Arabic}/u.test(firstLetter) &&
      persianLetters.test(text) && !urduLetters.test(text)) {
    return 'fa';
  }
  return undefined;
}
