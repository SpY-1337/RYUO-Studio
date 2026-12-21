export const PIN_STYLES=Object.freeze({
 matrix:{name:'Current cards',description:'Six large readings in two rows.'},
 bars:{name:'Current rails',description:'Six horizontal bars on the same scale.'},
 connector:{name:'Connector view',description:'A labelled six-channel connector schematic.'},
 dials:{name:'Instrument dials',description:'Six gauges with exact current values.'},
 columns:{name:'Power columns',description:'Six columns with a shared scale.'},
 thermal:{name:'Thermal map',description:'GPU sensor schematic beside all six currents.'}
});
export const pinStyle=value=>typeof value==='string'&&Object.hasOwn(PIN_STYLES,value);
