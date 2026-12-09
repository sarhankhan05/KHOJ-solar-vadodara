import { pct } from '../../format';
import { Caption, DataTable, Details, Notice, SelectField } from './ui';

export default function PanelTab({ data, meta, shading, onShading }) {
  const { scores } = data.panels;
  const labels = meta.factor_labels;
  const winner = scores[0];

  return (
    <div className="tab-body">
      <h3>Which panel technology fits you?</h3>
      <Caption>
        A transparent score across roof space, price, shading, roof reflectivity, heat, aging
        and your target offset.
      </Caption>
      <div className="inline-field">
        <SelectField
          label="Shading on the array"
          value={shading}
          onChange={onShading}
          options={meta.shading_levels.map((s) => ({ value: s, label: s }))}
        />
      </div>

      <Notice kind="success" label="Best fit">
        {winner.option.label} fits best, a {winner.match_pct.toFixed(0)}% weighted match. Weakest
        factor: {labels[winner.weakest_factor]}.
      </Notice>

      <DataTable
        caption="Panel technology match"
        columns={[
          { key: 'tech', label: 'Technology' },
          { key: 'match', label: 'Match', numeric: true },
          { key: 'strong', label: 'Strongest' },
          { key: 'weak', label: 'Weakest' },
        ]}
        rows={scores.map((s) => ({
          tech: s.option.label,
          match: `${s.match_pct.toFixed(0)}%`,
          strong: labels[s.strongest_factor],
          weak: labels[s.weakest_factor],
        }))}
      />

      <Details summary="See how each score is built">
        <DataTable
          caption="Factor scores for each technology"
          columns={[
            { key: 'tech', label: 'Technology' },
            { key: 'match', label: 'Match %', numeric: true },
            { key: 'roof', label: 'Roof', numeric: true },
            { key: 'budget', label: 'Budget', numeric: true },
            { key: 'shading', label: 'Shading', numeric: true },
            { key: 'albedo', label: 'Albedo', numeric: true },
            { key: 'temp', label: 'Temp', numeric: true },
            { key: 'degr', label: 'Degrad.', numeric: true },
            { key: 'offset', label: 'Offset', numeric: true },
          ]}
          rows={scores.map((s) => ({
            tech: s.option.label,
            match: `${s.match_pct.toFixed(0)}%`,
            roof: pct(s.factor_scores.roof_fit),
            budget: pct(s.factor_scores.budget),
            shading: pct(s.factor_scores.shading),
            albedo: pct(s.factor_scores.albedo_mounting),
            temp: pct(s.factor_scores.temperature),
            degr: pct(s.factor_scores.degradation),
            offset: pct(s.factor_scores.target_offset),
          }))}
        />
      </Details>
      <Caption>
        Decision support, not a final design: this is a weighted matrix, not a trained model (20
        field records cannot train one). Bifacial is penalised when shaded or flush-mounted.
      </Caption>
    </div>
  );
}
