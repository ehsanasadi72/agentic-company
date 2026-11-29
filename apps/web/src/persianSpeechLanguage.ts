// Leave unmarked or ambiguous text in the surrounding language.
const persianLetters = /[\u067e\u0686\u0698\u06af\u06a9\u06cc]/u;
const urduLetters = /[\u0679\u0688\u0691\u06ba\u06be\u06c1\u06d2\u06d3]/u;

export function persianSpeechLanguage(text: string): 'fa' | undefined {
  const firstLetter = text.match(/\p{Letter}/u)?.[0];
  if (firstLetter && /\p{Script=Arabic}/u.test(firstLetter) &&
      persianLetters.test(text) && !urduLetters.test(text)) {
    return 'fa';
  }
  return undefined;
}
