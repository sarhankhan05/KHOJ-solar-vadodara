import ShiftGuide from '../components/shift/ShiftGuide';
import { Listen } from '../components/ui';
import { useT } from '../i18n';
import { adviceText } from '../i18n/tips';

const GROUPS = ['high', 'medium', 'info'];

export default function Tips({ data, request }) {
  const { t, lang } = useT();

  return (
    <div className="stack pad" style={{ paddingTop: 'calc(1rem + var(--safe-top))' }}>
      <h1>{t('tips.title')}</h1>
      <div><Listen text={t('tips.title')} /></div>

      {GROUPS.map((g) => {
        const items = data.advice.filter((a) => a.priority === g);
        if (!items.length) return null;
        return (
          <section key={g} className="stack sm">
            <h2 className={`tipgroup ${g}`}>{t(`tips.${g}`)}</h2>
            {items.map((a) => {
              const x = adviceText(t, lang, a);
              return (
                <div key={a.title} className={`cell ${g === 'high' ? 'on' : ''}`}><div className="in stack sm">
                  <strong className="advtitle">{x.title}</strong>
                  <p>{x.body}</p>
                  {x.original && <details className="more"><summary>{t('tips.english')}</summary><p className="muted" lang="en">{x.original}</p></details>}
                </div></div>
              );
            })}
          </section>
        );
      })}

      {request && <ShiftGuide request={request} />}
    </div>
  );
}
