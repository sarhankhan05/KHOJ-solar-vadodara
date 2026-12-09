import { inr, num, paybackText } from '../../format';

/**
 * The three answers a homeowner came for. The recommended size leads, and the
 * roof meter shows the one comparison that decides it: what the bill needs
 * against what the roof can hold.
 */
export default function Answers({ data }) {
  const { summary, sizing } = data;
  const { roof_kwp: roofKwp, demand_kwp: demandKwp, final_kwp: finalKwp } = sizing;
  const roofLimited = sizing.limiting_factor === 'roof';
  const fill = roofKwp ? Math.min(100, (finalKwp / roofKwp) * 100) : null;
  const demandMark = roofKwp ? Math.min(100, (demandKwp / roofKwp) * 100) : null;

  return (
    <section className="answers" aria-label="Your three answers">
      <div className="answer answer-lead">
        <p className="answer-label">Recommended system</p>
        <p className="answer-value lead-value">
          {summary.recommended_kwp.toFixed(2)}<span className="unit"> kWp</span>
        </p>
        <p className="answer-caption">Panel capacity that covers your target offset</p>

        {roofKwp != null && (
          <div className="roof-meter">
            <div
              className="roof-track"
              role="img"
              aria-label={`Recommended ${finalKwp.toFixed(1)} kWp of the ${roofKwp.toFixed(1)} kWp your roof can hold. ${roofLimited ? 'Limited by roof area.' : 'Limited by your use.'}`}
            >
              <div className="roof-fill" style={{ width: `${fill}%` }} />
              {!roofLimited && (
                <div className="roof-mark" style={{ left: `${demandMark}%` }} />
              )}
            </div>
            <p className="roof-legend">
              Your use needs <strong>{num(demandKwp, 1)} kWp</strong>. Your roof can hold{' '}
              <strong>{num(roofKwp, 1)} kWp</strong>.{' '}
              {roofLimited ? 'The roof is the limit.' : 'Your use is the limit, not your roof.'}
            </p>
          </div>
        )}
      </div>

      <div className="answer">
        <p className="answer-label">Pays for itself in</p>
        <p className="answer-value">{paybackText(summary.payback_years)}</p>
        <p className="answer-caption">Savings equal your cost after subsidy</p>
      </div>

      <div className="answer">
        <p className="answer-label">25-year net gain</p>
        <p className="answer-value">{inr(summary.net_25y_gain_inr)}</p>
        <p className="answer-caption">After O&amp;M and one inverter replacement</p>
      </div>
    </section>
  );
}
