// The advice engine writes English. For Hindi and Gujarati we show a plain-language
// version keyed by the engine's exact English title. backend/tests/test_api.py fails
// if the engine's titles ever change, so this list cannot drift silently.
export const ADVICE_SLUGS = {
  'Get a shade survey before finalising the layout': 'shade',
  'Your roof is the limit, not your bill': 'roofLimit',
  'Apply for a sanctioned-load increase': 'loadIncrease',
  'You may be oversizing': 'oversize',
  '80-90% offset usually gives the best return': 'offset',
  'Bifacial may not pay on a dark roof': 'bifacial',
  'Payback is long - shop around': 'shop',
  'Clean more often November-May': 'clean',
  'Apply for the subsidy and net metering before installation': 'subsidy',
  'Keep your nameplate and warranty documents': 'docs',
  'No backup during outages without a battery': 'battery',
};

/** Returns { title, body, original } where `original` is the engine's English text. */
export function adviceText(t, lang, item) {
  const slug = ADVICE_SLUGS[item.title];
  if (lang === 'en' || !slug) return { title: item.title, body: item.detail, original: null };
  return { title: t(`advice.${slug}.t`), body: t(`advice.${slug}.b`), original: `${item.title}. ${item.detail}` };
}
