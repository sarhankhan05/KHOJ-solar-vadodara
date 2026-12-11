// The engine and the API use English names as keys. These helpers translate them only
// for display; the English key is still what goes back to the API.
const ROOF = {
  'Bare concrete': 'roof.concrete',
  'Terracotta tiles': 'roof.terracotta',
  'China mosaic': 'roof.mosaic',
  'White cool roof': 'roof.white',
  'Metal sheet': 'roof.metal',
  Others: 'roof.others',
};
export const roofLabel = (t, label) => (ROOF[label] ? t(ROOF[label]) : label);

const APPLIANCE = {
  washing_machine: 'app.washing_machine',
  dishwasher: 'app.dishwasher',
  water_heater: 'app.water_heater',
  ac_precool: 'app.ac_precool',
  ev_charging: 'app.ev_charging',
  water_pump: 'app.water_pump',
  ev_two_wheeler: 'app.ev_two_wheeler',
};
export const applianceLabel = (t, key, fallback) => (APPLIANCE[key] ? t(APPLIANCE[key]) : fallback);

const SHADING = { None: 'shade.None', Low: 'shade.Low', Moderate: 'shade.Moderate', High: 'shade.High' };
export const shadingLabel = (t, level) => (SHADING[level] ? t(SHADING[level]) : level);
