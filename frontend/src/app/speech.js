// "Listen" support for people who find reading hard. Uses the phone's own voices.
import { useEffect, useState } from 'react';

const LOCALE = { en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' };

const supported = () => typeof window !== 'undefined' && 'speechSynthesis' in window;

function hasVoice(lang) {
  const prefix = LOCALE[lang].slice(0, 2).toLowerCase();
  return window.speechSynthesis
    .getVoices()
    .some((v) => v.lang.toLowerCase().replace('_', '-').startsWith(prefix));
}

/** True when this device has a voice for the chosen language (so the button is honest). */
export function useCanSpeak(lang) {
  const [can, setCan] = useState(false);
  useEffect(() => {
    if (!supported()) return undefined;
    const update = () => setCan(hasVoice(lang));
    update();
    window.speechSynthesis.addEventListener?.('voiceschanged', update);
    return () => window.speechSynthesis.removeEventListener?.('voiceschanged', update);
  }, [lang]);
  return can;
}

export function speak(text, lang) {
  if (!supported()) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = LOCALE[lang];
  u.rate = 0.9;
  window.speechSynthesis.speak(u);
}

export function stopSpeaking() {
  if (supported()) window.speechSynthesis.cancel();
}
